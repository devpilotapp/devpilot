"""Ruff integration. Ruff parses source; it does not execute repository code."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

RUFF_RULESET = ["E4", "E7", "E9", "F4", "F5", "F6", "F7", "F8"]


def run_ruff(root: Path, inventory: dict[str, Any], timeout_seconds: int = 20) -> dict[str, Any]:
    executable = shutil.which("ruff")
    if not executable:
        return {
            "tool": "ruff",
            "status": "unavailable",
            "findings": [],
            "message": "Install DevPilot's development extras or add Ruff to PATH.",
        }
    python_paths = [
        item["path"]
        for item in inventory.get("files", [])
        if item["path"].endswith((".py", ".pyi"))
    ]
    if not python_paths:
        return {
            "tool": "ruff",
            "status": "skipped",
            "findings": [],
            "message": "No Python files found.",
        }
    all_findings: list[dict[str, Any]] = []
    chunks = [python_paths[index : index + 100] for index in range(0, len(python_paths), 100)]
    for chunk in chunks:
        try:
            result = subprocess.run(
                [
                    executable,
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
                env={"PATH": str(Path(executable).parent), "HOME": str(root)},
            )
        except subprocess.TimeoutExpired:
            return {
                "tool": "ruff",
                "status": "timeout",
                "findings": all_findings[:1000],
                "message": "Ruff exceeded its time limit.",
            }
        except OSError:
            return {
                "tool": "ruff",
                "status": "error",
                "findings": all_findings[:1000],
                "message": "Ruff could not be started.",
            }
        try:
            findings = json.loads(result.stdout or "[]")
        except json.JSONDecodeError:
            return {
                "tool": "ruff",
                "status": "error",
                "findings": all_findings[:1000],
                "message": "Ruff returned invalid JSON.",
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
    }
