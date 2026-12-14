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
    package = root / "package.json"
    package_text = ""
    if package.is_file() and not package.is_symlink():
        try:
            package_text = package.read_text(encoding="utf-8", errors="replace")[:500_000]
        except OSError:
            pass
    if "manage.py" in names:
        frameworks.add("Django")
    joined = "\n".join(paths)
    dependencies = {item["name"].lower() for item in _dependencies(root)}
    for label, marker in (("FastAPI", "fastapi"), ("Flask", "flask"), ("Django", "django")):
        if (
            marker in package_text.lower()
            or marker in dependencies
            or re.search(rf"\b{marker}\b", joined, re.I)
        ):
            frameworks.add(label)
    for label, marker in (
        ("React", '"react"'),
        ("Next.js", '"next"'),
        ("Vue", '"vue"'),
        ("Svelte", '"svelte"'),
    ):
        if marker in package_text:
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
        path = Path(rel)
        module = ".".join(path.with_suffix("").parts)
        if module.endswith(".__init__"):
            module = module[: -len(".__init__")]
        modules[module] = rel
    top_levels = {module.split(".", 1)[0] for module in modules}
    edges: set[tuple[str, str]] = set()
    for rel in python_files[:2000]:
        try:
            source = (root / rel).read_text(encoding="utf-8", errors="replace")[:512_000]
            tree = ast.parse(source, filename=rel)
        except (OSError, SyntaxError, ValueError):
            continue
        source_module = ".".join(Path(rel).with_suffix("").parts)
        if source_module.endswith(".__init__"):
            source_module = source_module[: -len(".__init__")]
        source_top = source_module.split(".", 1)[0]
        for node in ast.walk(tree):
            imported = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported = [node.module]
            for target in imported:
                target_top = target.split(".", 1)[0]
                if target_top in top_levels and target_top != source_top:
                    edges.add((rel, target))
    return [{"source": src, "target": dst} for src, dst in sorted(edges)[:2000]]


def scan_repository(
    path: str | Path, max_files: int = 10_000, max_file_bytes: int = 524_288
) -> dict[str, Any]:
    root = resolve_repository(path)
    files: list[dict[str, Any]] = []
    language_counts: Counter[str] = Counter()
    ignored_count = 0
    truncated = False
    for current, dirs, names in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        dirs[:] = sorted(
            name
            for name in dirs
            if name not in DEFAULT_IGNORES and not (current_path / name).is_symlink()
        )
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
