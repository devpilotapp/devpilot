"""Diff two saved repository analyses without re-reading repository contents."""

from __future__ import annotations

from typing import Any


def _by_path(inventory: dict[str, Any]) -> dict[str, int]:
    files = inventory.get("files", [])
    if not isinstance(files, list):
        return {}
    result = {}
    for item in files:
        if isinstance(item, dict) and isinstance(item.get("path"), str):
            size = item.get("size_bytes", 0)
            result[item["path"]] = size if isinstance(size, int) and size >= 0 else 0
    return result


def _dependencies(inventory: dict[str, Any]) -> dict[str, dict[str, str]]:
    items = inventory.get("dependencies", [])
    if not isinstance(items, list):
        return {}
    result = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            continue
        name = item["name"].strip().lower()
        if name:
            result[name] = {
                "name": item["name"],
                "constraint": str(item.get("constraint", "")),
                "source": str(item.get("source", "")),
            }
    return result


def compare_analyses(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Return bounded, deterministic changes between two persisted report objects."""
    before = previous.get("result", {})
    after = current.get("result", {})
    old_inventory = before.get("inventory", {})
    new_inventory = after.get("inventory", {})
    if not isinstance(old_inventory, dict):
        old_inventory = {}
    if not isinstance(new_inventory, dict):
        new_inventory = {}

    old_files = _by_path(old_inventory)
    new_files = _by_path(new_inventory)
    added = sorted(new_files.keys() - old_files.keys())
    removed = sorted(old_files.keys() - new_files.keys())
    modified = sorted(
        path for path in old_files.keys() & new_files.keys() if old_files[path] != new_files[path]
    )
    old_languages = old_inventory.get("language_counts", {})
    new_languages = new_inventory.get("language_counts", {})
    if not isinstance(old_languages, dict):
        old_languages = {}
    if not isinstance(new_languages, dict):
        new_languages = {}
    language_deltas = {
        name: int(new_languages.get(name, 0) or 0) - int(old_languages.get(name, 0) or 0)
        for name in sorted(old_languages.keys() | new_languages.keys())
    }
    language_deltas = {name: delta for name, delta in language_deltas.items() if delta}

    old_dependencies = _dependencies(old_inventory)
    new_dependencies = _dependencies(new_inventory)
    dependency_added = [
        new_dependencies[name] for name in sorted(new_dependencies.keys() - old_dependencies.keys())
    ]
    dependency_removed = [
        old_dependencies[name] for name in sorted(old_dependencies.keys() - new_dependencies.keys())
    ]
    dependency_changed = [
        {"before": old_dependencies[name], "after": new_dependencies[name]}
        for name in sorted(old_dependencies.keys() & new_dependencies.keys())
        if old_dependencies[name] != new_dependencies[name]
    ]

    old_static = before.get("static_analysis", {})
    new_static = after.get("static_analysis", {})
    old_quality = before.get("code_quality", {})
    new_quality = after.get("code_quality", {})
    old_static_findings = old_static.get("findings", []) if isinstance(old_static, dict) else []
    new_static_findings = new_static.get("findings", []) if isinstance(new_static, dict) else []
    old_quality_findings = old_quality.get("findings", []) if isinstance(old_quality, dict) else []
    new_quality_findings = new_quality.get("findings", []) if isinstance(new_quality, dict) else []
    old_metrics = old_quality.get("metrics", {}) if isinstance(old_quality, dict) else {}
    new_metrics = new_quality.get("metrics", {}) if isinstance(new_quality, dict) else {}
    if not isinstance(old_metrics, dict):
        old_metrics = {}
    if not isinstance(new_metrics, dict):
        new_metrics = {}
    metric_deltas = {
        key: int(new_metrics.get(key, 0) or 0) - int(old_metrics.get(key, 0) or 0)
        for key in (
            "source_files",
            "total_lines",
            "code_lines",
            "python_functions",
            "python_classes",
            "complexity_hotspots",
        )
    }
    return {
        "previous_analysis_id": previous.get("id"),
        "current_analysis_id": current.get("id"),
        "quality_comparable": bool(old_metrics) and bool(new_metrics),
        "files": {
            "previous": old_inventory.get("files_scanned", len(old_files)),
            "current": new_inventory.get("files_scanned", len(new_files)),
            "delta": int(new_inventory.get("files_scanned", len(new_files)) or 0)
            - int(old_inventory.get("files_scanned", len(old_files)) or 0),
            "added": added[:500],
            "removed": removed[:500],
            "modified_size": modified[:500],
            "changes_truncated": any(len(items) > 500 for items in (added, removed, modified)),
        },
        "language_deltas": language_deltas,
        "dependencies": {
            "added": dependency_added[:500],
            "removed": dependency_removed[:500],
            "changed": dependency_changed[:500],
            "changes_truncated": any(
                len(items) > 500
                for items in (dependency_added, dependency_removed, dependency_changed)
            ),
        },
        "findings": {
            "static_previous": len(old_static_findings),
            "static_current": len(new_static_findings),
            "static_delta": len(new_static_findings) - len(old_static_findings),
            "quality_previous": len(old_quality_findings),
            "quality_current": len(new_quality_findings),
            "quality_delta": len(new_quality_findings) - len(old_quality_findings),
        },
        "quality_metric_deltas": metric_deltas,
    }
