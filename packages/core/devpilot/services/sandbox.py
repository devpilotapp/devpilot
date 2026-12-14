"""Strict Docker-only pytest runner. Never falls back to host execution."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from devpilot.intelligence.scanner import resolve_repository

ALLOWED_COMMANDS = {"python -m pytest", "python -m pytest -q", "pytest", "pytest -q"}


def run_tests(
    repository: str | Path, command: str, image: str, timeout_seconds: int = 300
) -> dict[str, Any]:
    if command not in ALLOWED_COMMANDS:
        return {
            "status": "rejected",
            "exit_code": None,
            "output": "Only the exact pytest commands listed in the API are allowed.",
        }
    try:
        root = resolve_repository(repository)
    except ValueError as exc:
        return {"status": "rejected", "exit_code": None, "output": str(exc)}
    docker = shutil.which("docker")
    if not docker:
        return {
            "status": "unavailable",
            "exit_code": None,
            "output": "Docker CLI is unavailable; no tests were executed.",
        }
    try:
        health = subprocess.run(
            [docker, "info", "--format", "{{.ServerVersion}}"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {
            "status": "unavailable",
            "exit_code": None,
            "output": "Docker engine did not respond; no tests were executed.",
        }
    if health.returncode != 0:
        return {
            "status": "unavailable",
            "exit_code": None,
            "output": "Docker engine is not available; no tests were executed.",
        }
    image_check = subprocess.run(
        [docker, "image", "inspect", image],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        shell=False,
    )
    if image_check.returncode != 0:
        return {
            "status": "unavailable",
            "exit_code": None,
            "output": f"Sandbox image {image!r} is not installed; build it using docker/sandbox.Dockerfile first.",
        }
    try:
        result = subprocess.run(
            [
                docker,
                "run",
                "--rm",
                "--pull=never",
                "--network=none",
                "--cpus=1",
                "--memory=512m",
                "--pids-limit=128",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,size=64m",
                "--mount",
                f"type=bind,src={root},dst=/workspace,readonly",
                "--workdir",
                "/workspace",
                image,
                "python",
                "-m",
                "pytest",
                "-q",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = ((exc.stdout or "") + "\n" + (exc.stderr or ""))[-8000:]
        return {"status": "timeout", "exit_code": None, "output": output}
    except OSError:
        return {
            "status": "error",
            "exit_code": None,
            "output": "Docker test container could not be started.",
        }
    output = (result.stdout + "\n" + result.stderr)[-8000:]
    return {
        "status": "completed" if result.returncode == 0 else "failed",
        "exit_code": result.returncode,
        "output": output,
    }
