"""Bounded, read-only repository inventory; never follows symlinks or executes project code."""

from __future__ import annotations

import ast
import json
import os
import re
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

from pathspec import GitIgnoreSpec

DEFAULT_IGNORES = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    "coverage",
    ".next",
    ".idea",
    ".vscode",
    "vendor",
    "target",
}
SECRET_FILE_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519"}
LANGUAGE_SUFFIXES = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".kt": "Kotlin",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".c": "C",
    ".h": "C/C++",
    ".hpp": "C++",
    ".swift": "Swift",
    ".scala": "Scala",
    ".sh": "Shell",
    ".bash": "Shell",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "CSS",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".json": "JSON",
    ".toml": "TOML",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".md": "Markdown",
    ".mdx": "Markdown",
}
DEPENDENCY_FILES = {"pyproject.toml", "requirements.txt", "package.json", "go.mod", "Cargo.toml"}
MAX_REPORTED_FILES = 2000
MAX_GITIGNORE_BYTES = 1_048_576


class RepositoryError(ValueError):
    """The repository path is invalid or cannot be safely inspected."""


def resolve_repository(
    path: str | Path, allowed_roots: tuple[str | Path, ...] | None = None
) -> Path:
    try:
        root = Path(path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise RepositoryError("Repository path does not exist or cannot be resolved") from exc
    if not root.is_dir():
        raise RepositoryError("Repository path must be a directory")
    if allowed_roots is not None:
        for allowed_root in allowed_roots:
            try:
                resolved_allowed_root = Path(allowed_root).expanduser().resolve(strict=True)
            except (OSError, RuntimeError):
                continue
            if resolved_allowed_root.is_dir() and (
                root == resolved_allowed_root or resolved_allowed_root in root.parents
            ):
                return root
        raise RepositoryError("Repository path must be inside an allowed repository root")
    return root


def _dependencies(path: Path) -> list[dict[str, str]]:
    found: dict[tuple[str, str], dict[str, str]] = {}
    pyproject = path / "pyproject.toml"
    if pyproject.is_file() and not pyproject.is_symlink():
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8")[:200_000])
            project = data.get("project", {})
            for name, version in _normalize_deps(project.get("dependencies", [])):
                found[(name, version)] = {
                    "name": name,
                    "constraint": version,
                    "source": "pyproject.toml",
                }
            optional = project.get("optional-dependencies", {})
            if isinstance(optional, dict):
                for group in optional.values():
                    for name, version in _normalize_deps(group):
                        found[(name, version)] = {
                            "name": name,
                            "constraint": version,
                            "source": "pyproject.toml",
                        }
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            pass
    requirements = path / "requirements.txt"
    if requirements.is_file() and not requirements.is_symlink():
        try:
            for raw in requirements.read_text(encoding="utf-8", errors="replace").splitlines()[
                :2000
            ]:
                line = raw.split("#", 1)[0].strip()
                match = re.match(r"([A-Za-z0-9_.-]+)\s*([<>=!~].*)?$", line)
                if match:
                    name, version = match.group(1), (match.group(2) or "").strip()
                    found[(name.lower(), version)] = {
                        "name": name,
                        "constraint": version,
                        "source": "requirements.txt",
                    }
        except OSError:
            pass
    package = path / "package.json"
    if package.is_file() and not package.is_symlink():
        try:
            data = json.loads(package.read_text(encoding="utf-8")[:500_000])
            for section in ("dependencies", "devDependencies", "peerDependencies"):
                for name, version in data.get(section, {}).items():
                    found[(name, str(version))] = {
                        "name": name,
                        "constraint": str(version),
                        "source": "package.json",
                    }
        except (OSError, UnicodeError, json.JSONDecodeError, AttributeError):
            pass
    for manifest in ("go.mod", "Cargo.toml"):
        if (path / manifest).is_file() and not (path / manifest).is_symlink():
            found[(manifest, "manifest-present")] = {
                "name": manifest,
                "constraint": "",
                "source": manifest,
            }
    return sorted(found.values(), key=lambda item: (item["name"].lower(), item["source"]))[:2000]


def _normalize_deps(items: Any) -> list[tuple[str, str]]:
    if not isinstance(items, list):
        return []
    result = []
    for raw in items[:2000]:
        if isinstance(raw, str):
            match = re.match(r"([A-Za-z0-9_.-]+)\s*(.*)", raw)
            if match:
                result.append((match.group(1).lower(), match.group(2).strip()))
    return result


def _frameworks(root: Path, paths: list[str]) -> list[str]:
    names = set(paths)
    frameworks: set[str] = set()
    if "manage.py" in names:
        frameworks.add("Django")
    joined = "\n".join(paths)
    dependencies = {item["name"].lower() for item in _dependencies(root)}
    for label, marker in (("FastAPI", "fastapi"), ("Flask", "flask"), ("Django", "django")):
        if marker in dependencies or re.search(rf"\b{marker}\b", joined, re.I):
            frameworks.add(label)
    for label, marker in (
        ("React", "react"),
        ("Next.js", "next"),
        ("Vue", "vue"),
        ("Svelte", "svelte"),
    ):
        if marker in dependencies:
            frameworks.add(label)
    if "Cargo.toml" in names:
        frameworks.add("Rust Cargo")
    if "go.mod" in names:
        frameworks.add("Go modules")
    if any(name.endswith(".sln") for name in names):
        frameworks.add(".NET solution")
    return sorted(frameworks)


def _python_import_graph(root: Path, python_files: list[str]) -> list[dict[str, str]]:
    modules: dict[str, str] = {}
    for rel in python_files:
        parts = list(Path(rel).with_suffix("").parts)
        if parts and parts[-1] == "__init__":
            parts.pop()
        module = ".".join(parts)
        if module:
            modules[module] = rel
    edges: set[tuple[str, str]] = set()
    for rel in python_files[:2000]:
        try:
            source = (root / rel).read_text(encoding="utf-8", errors="replace")[:512_000]
            tree = ast.parse(source, filename=rel)
        except (OSError, SyntaxError, ValueError):
            continue
        source_parts = list(Path(rel).with_suffix("").parts)
        is_package = bool(source_parts and source_parts[-1] == "__init__")
        if is_package:
            source_parts.pop()
        source_module = ".".join(source_parts)
        package = source_module if is_package else source_module.rpartition(".")[0]
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in modules:
                        edges.add((rel, alias.name))
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    package_parts = package.split(".") if package else []
                    parents_to_remove = node.level - 1
                    if parents_to_remove >= len(package_parts):
                        base = ""
                    else:
                        base = ".".join(package_parts[: len(package_parts) - parents_to_remove])
                    if node.module:
                        base = f"{base}.{node.module}" if base else node.module
                if base in modules:
                    edges.add((rel, base))
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    target = f"{base}.{alias.name}" if base else alias.name
                    if target in modules:
                        edges.add((rel, target))
    return [{"source": src, "target": dst} for src, dst in sorted(edges)[:2000]]


def _is_gitignored(path: str, is_directory: bool, specs: list[tuple[str, GitIgnoreSpec]]) -> bool:
    ignored = False
    for scope, spec in specs:
        if scope and path != scope and not path.startswith(f"{scope}/"):
            continue
        relative = path[len(scope) :].lstrip("/") if scope else path
        if not relative:
            continue
        candidate = f"{relative}/" if is_directory else relative
        result = spec.check_file(candidate)
        if result.include is not None:
            ignored = result.include
    return ignored


def scan_repository(
    path: str | Path,
    max_files: int = 10_000,
    max_file_bytes: int = 524_288,
    allowed_roots: tuple[str | Path, ...] | None = None,
) -> dict[str, Any]:
    root = resolve_repository(path, allowed_roots)
    files: list[dict[str, Any]] = []
    language_counts: Counter[str] = Counter()
    ignored_count = 0
    scan_errors = 0
    truncated = False
    ignore_specs_by_dir: dict[str, list[tuple[str, GitIgnoreSpec]]] = {"": []}

    def record_walk_error(_error: OSError) -> None:
        nonlocal scan_errors
        scan_errors += 1

    for current, dirs, names in os.walk(
        root, topdown=True, followlinks=False, onerror=record_walk_error
    ):
        current_path = Path(current)
        relative_dir = current_path.relative_to(root).as_posix()
        if relative_dir == ".":
            relative_dir = ""
        current_specs = ignore_specs_by_dir.get(relative_dir, [])
        ignore_file = current_path / ".gitignore"
        if ignore_file.is_file() and not ignore_file.is_symlink():
            try:
                if ignore_file.stat(follow_symlinks=False).st_size > MAX_GITIGNORE_BYTES:
                    scan_errors += 1
                else:
                    contents = ignore_file.read_text(encoding="utf-8")
                    current_specs = [
                        *current_specs,
                        (
                            relative_dir,
                            GitIgnoreSpec.from_lines("gitwildmatch", contents.splitlines()),
                        ),
                    ]
            except (OSError, UnicodeError):
                scan_errors += 1

        kept_dirs = []
        for name in sorted(dirs):
            directory = current_path / name
            rel = directory.relative_to(root).as_posix()
            if (
                name not in DEFAULT_IGNORES
                and not directory.is_symlink()
                and not _is_gitignored(rel, True, current_specs)
            ):
                kept_dirs.append(name)
                ignore_specs_by_dir[rel] = current_specs
        dirs[:] = kept_dirs
        for name in sorted(names):
            item = current_path / name
            if (
                item.is_symlink()
                or name in SECRET_FILE_NAMES
                or name.startswith(".env.")
                and name not in {".env.example", ".env.sample"}
            ):
                ignored_count += 1
                continue
            try:
                stat = item.stat(follow_symlinks=False)
                rel = item.relative_to(root).as_posix()
            except OSError:
                ignored_count += 1
                scan_errors += 1
                continue
            if _is_gitignored(rel, False, current_specs):
                ignored_count += 1
                continue
            if not item.is_file() or stat.st_size > max_file_bytes:
                ignored_count += 1
                continue
            if len(files) >= max_files:
                truncated = True
                break
            suffix = item.suffix.lower()
            language = LANGUAGE_SUFFIXES.get(suffix, "Other")
            language_counts[language] += 1
            files.append({"path": rel, "size_bytes": stat.st_size, "language": language})
        if truncated:
            break
    paths = [file["path"] for file in files]
    python_files = [rel for rel in paths if rel.endswith((".py", ".pyi"))]
    directory_counts = Counter(
        str(Path(rel).parent) for rel in paths if Path(rel).parent != Path(".")
    )
    reported_files = files[:MAX_REPORTED_FILES]
    return {
        "root_name": root.name,
        "root_path": str(root),
        "files_scanned": len(files),
        "ignored_files": ignored_count,
        "scan_errors": scan_errors,
        "truncated": truncated,
        "language_counts": dict(
            sorted(language_counts.items(), key=lambda item: (-item[1], item[0]))
        ),
        "frameworks": _frameworks(root, paths),
        "dependencies": _dependencies(root),
        "directories": [{"path": p, "files": n} for p, n in directory_counts.most_common(200)],
        "files": reported_files,
        "files_reported": len(reported_files),
        "file_list_limit": MAX_REPORTED_FILES,
        "file_list_truncated": len(files) > MAX_REPORTED_FILES,
        "import_graph": _python_import_graph(root, python_files),
        "limits": {"max_files": max_files, "max_file_bytes": max_file_bytes},
    }
