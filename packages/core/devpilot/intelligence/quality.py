"""Bounded, read-only code-quality and security signals derived from repository files."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

MAX_INSIGHT_FILES = 1000
MAX_INSIGHT_BYTES = 20 * 1024 * 1024
MAX_INSIGHT_FILE_BYTES = 256 * 1024
MAX_FINDINGS = 500
MAX_FILE_LOC_FINDINGS = 1000
SOURCE_SUFFIXES = {
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".java",
    ".kt",
    ".go",
    ".rs",
    ".rb",
    ".php",
    ".cs",
    ".cpp",
    ".cc",
    ".c",
    ".h",
    ".hpp",
    ".swift",
    ".scala",
    ".sh",
    ".bash",
    ".sql",
    ".html",
    ".css",
    ".scss",
    ".vue",
    ".svelte",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".md",
    ".mdx",
}
COMMENT_PREFIXES = {
    ".py": ("#",),
    ".pyi": ("#",),
    ".sh": ("#",),
    ".bash": ("#",),
    ".rb": ("#",),
    ".yaml": ("#",),
    ".yml": ("#",),
    ".toml": ("#",),
    ".js": ("//",),
    ".jsx": ("//",),
    ".mjs": ("//",),
    ".cjs": ("//",),
    ".ts": ("//",),
    ".tsx": ("//",),
    ".java": ("//",),
    ".kt": ("//",),
    ".go": ("//",),
    ".rs": ("//",),
    ".cs": ("//",),
    ".cpp": ("//",),
    ".cc": ("//",),
    ".c": ("//",),
    ".h": ("//",),
    ".hpp": ("//",),
    ".swift": ("//",),
    ".scala": ("//",),
    ".sql": ("--",),
}
TODO_PATTERN = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b", re.IGNORECASE)
SECRET_PATTERNS = (
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "github_token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    ),
    ("aws_access_key_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "credential_assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password|secret[_-]?key)"
            r"\b\s*[:=]\s*['\"]([^'\"\\\s]{20,})['\"]"
        ),
    ),
)


def _function_complexity(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    class BranchCounter(ast.NodeVisitor):
        def __init__(self) -> None:
            self.count = 1

        def visit_FunctionDef(self, child: ast.FunctionDef) -> None:
            if child is node:
                for item in child.body:
                    self.visit(item)

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Lambda(self, child: ast.Lambda) -> None:
            return

        def visit_If(self, child: ast.If) -> None:
            self.count += 1
            self.generic_visit(child)

        visit_For = visit_If
        visit_AsyncFor = visit_If
        visit_While = visit_If
        visit_IfExp = visit_If

        def visit_ExceptHandler(self, child: ast.ExceptHandler) -> None:
            self.count += 1
            self.generic_visit(child)

        def visit_BoolOp(self, child: ast.BoolOp) -> None:
            self.count += max(0, len(child.values) - 1)
            self.generic_visit(child)

        def visit_comprehension(self, child: ast.comprehension) -> None:
            self.count += len(child.ifs)
            self.generic_visit(child)

    counter = BranchCounter()
    for statement in node.body:
        counter.visit(statement)
    return counter.count


def _finding(
    category: str, severity: str, rule: str, path: str, line: int, message: str
) -> dict[str, Any]:
    return {
        "category": category,
        "severity": severity,
        "rule": rule,
        "path": path,
        "line": line,
        "message": message,
    }


def analyze_code_quality(root: Path, inventory: dict[str, Any]) -> dict[str, Any]:
    """Analyze a capped subset of inventoried source files without returning source text."""
    entries = [
        entry
        for entry in inventory.get("files", [])
        if isinstance(entry, dict)
        and isinstance(entry.get("path"), str)
        and Path(entry["path"]).suffix.lower() in SOURCE_SUFFIXES
    ]
    candidates = entries[:MAX_INSIGHT_FILES]
    severity_order = {"high": 0, "warning": 1, "info": 2}
    findings_by_severity: dict[str, list[dict[str, Any]]] = {key: [] for key in severity_order}
    total_findings = 0

    def record_finding(finding: dict[str, Any]) -> None:
        nonlocal total_findings
        total_findings += 1
        group = findings_by_severity[finding["severity"]]
        if len(group) < MAX_FINDINGS:
            group.append(finding)

    complexity_hotspots: list[dict[str, Any]] = []
    todo_counts = {"TODO": 0, "FIXME": 0, "HACK": 0, "XXX": 0}
    line_metrics = {"total": 0, "code": 0, "comments": 0, "blank": 0}
    python_functions = 0
    python_classes = 0
    python_parse_errors = 0
    files_analyzed = 0
    bytes_analyzed = 0
    oversized_files = 0
    unreadable_files = 0
    stopped_at_budget = False

    for entry in candidates:
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            unreadable_files += 1
            continue
        declared_size = entry.get("size_bytes", 0)
        if not isinstance(declared_size, int) or declared_size < 0:
            declared_size = 0
        if declared_size > MAX_INSIGHT_FILE_BYTES:
            oversized_files += 1
            continue
        if bytes_analyzed + declared_size > MAX_INSIGHT_BYTES:
            stopped_at_budget = True
            break
        target = root / relative
        try:
            resolved = target.resolve(strict=True)
            resolved.relative_to(root.resolve(strict=True))
            path_components = [target, *target.parents]
            has_symlink_component = any(
                component.is_symlink() for component in path_components if component != root
            )
            if has_symlink_component or not resolved.is_file():
                unreadable_files += 1
                continue
            with resolved.open("rb") as source_file:
                content = source_file.read(MAX_INSIGHT_FILE_BYTES + 1)
        except (OSError, RuntimeError, ValueError):
            unreadable_files += 1
            continue
        if len(content) > MAX_INSIGHT_FILE_BYTES or b"\x00" in content:
            oversized_files += 1
            continue
        if bytes_analyzed + len(content) > MAX_INSIGHT_BYTES:
            stopped_at_budget = True
            break
        text = content.decode("utf-8", errors="replace")
        bytes_analyzed += len(content)
        files_analyzed += 1
        suffix = relative.suffix.lower()
        lines = text.splitlines()
        file_line_count = len(lines)
        line_metrics["total"] += file_line_count
        comment_prefixes = COMMENT_PREFIXES.get(suffix, ())
        for line_number, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped:
                line_metrics["blank"] += 1
            elif comment_prefixes and stripped.startswith(comment_prefixes):
                line_metrics["comments"] += 1
            else:
                line_metrics["code"] += 1
            for marker in TODO_PATTERN.findall(line):
                normalized = marker.upper()
                todo_counts[normalized] += 1
                record_finding(
                    _finding(
                        "backlog",
                        "info" if normalized == "TODO" else "warning",
                        normalized.lower(),
                        relative.as_posix(),
                        line_number,
                        f"{normalized} marker found; source text is omitted.",
                    )
                )
            for rule, pattern in SECRET_PATTERNS:
                match = pattern.search(line)
                if match:
                    record_finding(
                        _finding(
                            "security",
                            "high",
                            rule,
                            relative.as_posix(),
                            line_number,
                            "Potential credential pattern detected; matched value is redacted.",
                        )
                    )
                    break

        if suffix in {".py", ".pyi"}:
            try:
                tree = ast.parse(text, filename=relative.as_posix())
            except (SyntaxError, ValueError, RecursionError):
                python_parse_errors += 1
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    python_functions += 1
                    complexity = _function_complexity(node)
                    if complexity >= 10:
                        hotspot = {
                            "path": relative.as_posix(),
                            "function": node.name,
                            "line": node.lineno,
                            "complexity": complexity,
                        }
                        complexity_hotspots.append(hotspot)
                        record_finding(
                            _finding(
                                "maintainability",
                                "warning",
                                "high_complexity",
                                relative.as_posix(),
                                node.lineno,
                                f"Function {node.name} has estimated cyclomatic complexity {complexity}.",
                            )
                        )
                elif isinstance(node, ast.ClassDef):
                    python_classes += 1

        if file_line_count > MAX_FILE_LOC_FINDINGS:
            record_finding(
                _finding(
                    "maintainability",
                    "warning",
                    "large_source_file",
                    relative.as_posix(),
                    1,
                    f"Source file exceeds {MAX_FILE_LOC_FINDINGS} lines.",
                )
            )

    dependencies = inventory.get("dependencies", [])
    if not isinstance(dependencies, list):
        dependencies = []
    exact_pins = 0
    ranged = 0
    unconstrained = 0
    for dependency in dependencies:
        if not isinstance(dependency, dict):
            continue
        constraint = str(dependency.get("constraint", "")).strip()
        source = str(dependency.get("source", ""))
        exact_comparator = re.fullmatch(r"(?:===|==)\s*[^\s,;]+", constraint)
        exact_npm_version = source == "package.json" and re.fullmatch(
            r"v?\d+\.\d+\.\d+(?:[-+][^\s,;]+)?", constraint
        )
        if exact_comparator or exact_npm_version:
            exact_pins += 1
        elif constraint and constraint not in {"*", "latest"}:
            ranged += 1
        else:
            unconstrained += 1
    if unconstrained:
        record_finding(
            _finding(
                "dependencies",
                "info",
                "unconstrained_dependencies",
                "",
                0,
                f"{unconstrained} detected dependencies have no version constraint.",
            )
        )

    reported = inventory.get("files", [])
    if not isinstance(reported, list):
        reported = []
    inventory_incomplete = bool(
        inventory.get("truncated")
        or inventory.get("file_list_truncated")
        or inventory.get("scan_errors")
        or len(reported) < inventory.get("files_scanned", len(reported))
    )
    coverage_complete = (
        not inventory_incomplete
        and len(entries) <= MAX_INSIGHT_FILES
        and not stopped_at_budget
        and oversized_files == 0
        and unreadable_files == 0
        and python_parse_errors == 0
        and files_analyzed == len(candidates)
    )
    complexity_hotspots.sort(key=lambda item: (-item["complexity"], item["path"], item["line"]))
    findings = [item for group in findings_by_severity.values() for item in group]
    findings.sort(
        key=lambda item: (
            severity_order.get(item["severity"], 3),
            item["category"],
            item["path"],
            item["line"],
        )
    )
    source_lines = line_metrics["total"]
    return {
        "status": "complete" if coverage_complete else "partial",
        "coverage": {
            "files_available": len(entries),
            "files_analyzed": files_analyzed,
            "files_limit": MAX_INSIGHT_FILES,
            "bytes_analyzed": bytes_analyzed,
            "bytes_limit": MAX_INSIGHT_BYTES,
            "per_file_bytes_limit": MAX_INSIGHT_FILE_BYTES,
            "oversized_files_skipped": oversized_files,
            "unreadable_files": unreadable_files,
            "python_parse_errors": python_parse_errors,
            "inventory_incomplete": inventory_incomplete,
        },
        "metrics": {
            "source_files": files_analyzed,
            "total_lines": source_lines,
            "code_lines": line_metrics["code"],
            "comment_lines_estimate": line_metrics["comments"],
            "blank_lines": line_metrics["blank"],
            "python_functions": python_functions,
            "python_classes": python_classes,
            "python_parse_errors": python_parse_errors,
            "complexity_hotspots": len(complexity_hotspots),
        },
        "complexity_hotspots": complexity_hotspots[:20],
        "debt_markers": todo_counts,
        "dependency_summary": {
            "detected": len(dependencies),
            "exact_pins": exact_pins,
            "ranged_constraints": ranged,
            "unconstrained": unconstrained,
        },
        "findings": findings[:MAX_FINDINGS],
        "findings_truncated": total_findings > MAX_FINDINGS,
    }
