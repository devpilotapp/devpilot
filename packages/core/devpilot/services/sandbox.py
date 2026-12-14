"""Strict Docker-only pytest runner. Never falls back to host execution."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from devpilot.intelligence.scanner import resolve_repository

COMMAND_ARGS = {
    "python -m pytest": ("python", "-m", "pytest"),
    "python -m pytest -q": ("python", "-m", "pytest", "-q"),
    "pytest": ("pytest",),
    "pytest -q": ("pytest", "-q"),
}


def run_tests(
    repository: str | Path,
    command: str,
    image: str,
    timeout_seconds: int = 300,
    allowed_roots: tuple[str | Path, ...] | None = None,
) -> dict[str, Any]:
    if command not in COMMAND_ARGS:
        return {
            "status": "rejected",
            "exit_code": None,
            "output": "Only the exact pytest commands listed in the API are allowed.",
        }
    try:
        root = resolve_repository(repository, allowed_roots)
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
    try:
        image_check = subprocess.run(
            [docker, "image", "inspect", image],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {
            "status": "unavailable",
            "exit_code": None,
            "output": "Sandbox image could not be checked; no tests were executed.",
        }
    if image_check.returncode != 0:
        return {
            "status": "unavailable",
            "exit_code": None,
            "output": f"Sandbox image {image!r} is not installed; build it using docker/sandbox.Dockerfile first.",
        }
    container_name = f"devpilot-test-{uuid4().hex}"
    try:
        result = subprocess.run(
            [
                docker,
                "run",
                "--name",
                container_name,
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
                *COMMAND_ARGS[command],
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        output = (stdout + "\n" + stderr)[-8000:]
        try:
            subprocess.run(
                [docker, "rm", "-f", container_name],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
                shell=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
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
