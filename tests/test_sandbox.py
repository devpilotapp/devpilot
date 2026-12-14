import subprocess
from types import SimpleNamespace

import pytest
from devpilot.services import sandbox


def test_sandbox_refuses_arbitrary_command(tmp_path):
    result = sandbox.run_tests(tmp_path, "bash -c 'rm -rf .'", "test-image")
    assert result["status"] == "rejected"


def test_sandbox_never_falls_back_to_host_when_docker_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: None)
    result = sandbox.run_tests(tmp_path, "python -m pytest", "test-image")
    assert result["status"] == "unavailable"
    assert "no tests were executed" in result["output"]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("python -m pytest", ["python", "-m", "pytest"]),
        ("python -m pytest -q", ["python", "-m", "pytest", "-q"]),
        ("pytest", ["pytest"]),
        ("pytest -q", ["pytest", "-q"]),
    ],
)
def test_sandbox_executes_the_exact_allowlisted_command(tmp_path, monkeypatch, command, expected):
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: "docker")
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    result = sandbox.run_tests(tmp_path, command, "test-image")
    assert result["status"] == "completed"
    assert calls[-1][-len(expected) :] == expected


def test_sandbox_removes_container_after_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: "docker")
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["run", "--name"]:
            raise subprocess.TimeoutExpired(args, kwargs["timeout"], output=b"partial")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    result = sandbox.run_tests(tmp_path, "python -m pytest -q", "test-image")
    assert result["status"] == "timeout"
    assert "partial" in result["output"]
    assert calls[-1][:2] == ["docker", "rm"]
    assert calls[-1][2] == "-f"
    assert calls[-1][3].startswith("devpilot-test-")
