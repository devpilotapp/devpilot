"""Repository analysis orchestration with explicit provenance per check."""

from pathlib import Path
from typing import Any

from devpilot.config import Settings
from devpilot.intelligence.quality import analyze_code_quality
from devpilot.intelligence.scanner import scan_repository
from devpilot.intelligence.static_analysis import run_ruff


def analyze_repository(path: str | Path, settings: Settings) -> dict[str, Any]:
    inventory = scan_repository(
        path,
        settings.max_files,
        settings.max_file_bytes,
        settings.allowed_repository_roots,
    )
    static = run_ruff(Path(inventory["root_path"]), inventory, settings.analysis_timeout_seconds)
    quality = analyze_code_quality(Path(inventory["root_path"]), inventory)
    return {
        "schema_version": "1.0",
        "inventory": inventory,
        "static_analysis": static,
        "code_quality": quality,
        "evidence": {
            "executed_tools": ["devpilot.repository_scanner"]
            + (["ruff"] if static["status"] == "completed" else []),
            "claims": "Only counts and findings returned by the scanner and named tools are represented.",
        },
    }
