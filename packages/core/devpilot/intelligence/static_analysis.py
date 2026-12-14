"""Ruff integration. Ruff parses source; it does not execute repository code."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

RUFF_RULESET = ["E4", "E7", "E9", "F4", "F5", "F6", "F7", "F8"]


def _ruff_command() -> list[str] | None:
    executable = shutil.which("ruff")
    if executable:
        return [executable]

    executable_name = "ruff.exe" if os.name == "nt" else "ruff"
    candidate = Path(sys.executable).resolve().parent / executable_name
    if candidate.is_file():
        return [str(candidate)]

    if importlib.util.find_spec("ruff") is not None:
        return [sys.executable, "-m", "ruff"]
    return None


def _analysis_scope(inventory: dict[str, Any], python_paths: list[str]) -> dict[str, Any]:
    language_counts = inventory.get("language_counts", {})
    observed = (
        language_counts.get("Python", len(python_paths))
        if isinstance(language_counts, dict)
        else len(python_paths)
    )
    if not isinstance(observed, int) or observed < 0:
        observed = len(python_paths)
    scan_errors = inventory.get("scan_errors", 0)
    if not isinstance(scan_errors, int) or scan_errors < 0:
        scan_errors = 0
    inventory_truncated = bool(inventory.get("truncated"))
    file_list_truncated = bool(inventory.get("file_list_truncated"))
    return {
        "python_files_selected": len(python_paths),
        "python_files_observed": observed,
        "scan_errors": scan_errors,
        "inventory_truncated": inventory_truncated,
        "file_list_truncated": file_list_truncated,
        "complete": (
            len(python_paths) >= observed
            and scan_errors == 0
            and not inventory_truncated
            and not file_list_truncated
        ),
    }


def run_ruff(root: Path, inventory: dict[str, Any], timeout_seconds: int = 20) -> dict[str, Any]:
    python_paths = [
        item["path"]
        for item in inventory.get("files", [])
        if item["path"].lower().endswith((".py", ".pyi"))
    ]
    scope = _analysis_scope(inventory, python_paths)
    if not python_paths:
        message = (
            "Python files were detected but are not present in the bounded file manifest."
            if scope["python_files_observed"]
            else "No Python files found."
        )
        return {
            "tool": "ruff",
            "status": "skipped",
            "findings": [],
            "message": message,
            "scope": scope,
        }

    command = _ruff_command()
    if not command:
        return {
            "tool": "ruff",
            "status": "unavailable",
            "findings": [],
            "message": "Install DevPilot's development extras or add Ruff to PATH.",
            "scope": scope,
        }

    all_findings: list[dict[str, Any]] = []
    chunks = [python_paths[index : index + 100] for index in range(0, len(python_paths), 100)]
    for chunk in chunks:
        try:
            result = subprocess.run(
                [
                    *command,
                    "check",
                    "--isolated",
                    "--select",
                    ",".join(RUFF_RULESET),
                    "--output-format",
                    "json",
                    "--",
                    *chunk,
                ],
                cwd=root,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
                shell=False,
                env={"PATH": str(Path(command[0]).resolve().parent), "HOME": str(root)},
            )
        except subprocess.TimeoutExpired:
            return {
                "tool": "ruff",
                "status": "timeout",
                "findings": all_findings[:1000],
                "message": "Ruff exceeded its time limit.",
                "scope": scope,
            }
        except OSError:
            return {
                "tool": "ruff",
                "status": "error",
                "findings": all_findings[:1000],
                "message": "Ruff could not be started.",
                "scope": scope,
            }
        if result.returncode not in (0, 1):
            return {
                "tool": "ruff",
                "status": "error",
                "exit_code": result.returncode,
                "findings": all_findings[:1000],
                "message": "Ruff failed to analyze the selected files.",
                "scope": scope,
            }
        try:
            findings = json.loads(result.stdout or "[]")
        except json.JSONDecodeError:
            return {
                "tool": "ruff",
                "status": "error",
                "findings": all_findings[:1000],
                "message": "Ruff returned invalid JSON.",
                "scope": scope,
            }
        for finding in findings:
            all_findings.append(
                {
                    "code": finding.get("code"),
                    "message": finding.get("message"),
                    "path": finding.get("filename"),
                    "row": finding.get("location", {}).get("row"),
                    "column": finding.get("location", {}).get("column"),
                    "severity": "warning",
                }
            )
    return {
        "tool": "ruff",
        "status": "completed",
        "ruleset": RUFF_RULESET,
        "findings": all_findings[:1000],
        "files_checked": len(python_paths),
        "truncated": len(all_findings) > 1000,
        "scope": scope,
    }
