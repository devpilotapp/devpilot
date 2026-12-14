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


@pytest.mark.parametrize("failure", ["os_error", "timeout"])
def test_sandbox_handles_image_inspection_failure_without_running_tests(
    tmp_path, monkeypatch, failure
):
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: "docker")
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["info", "--format"]:
            return SimpleNamespace(returncode=0, stdout="test", stderr="")
        if failure == "os_error":
            raise PermissionError("docker socket unavailable")
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)

    result = sandbox.run_tests(tmp_path, "python -m pytest", "test-image")

    assert result["status"] == "unavailable"
    assert result["exit_code"] is None
    assert "no tests were executed" in result["output"]
    assert len(calls) == 2
    assert calls[-1][1:3] == ["image", "inspect"]


def test_sandbox_rechecks_allowed_roots_before_docker(tmp_path, monkeypatch):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    linked = allowed / "linked"
    try:
        linked.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation is unavailable")
    monkeypatch.setattr(sandbox.shutil, "which", lambda _name: pytest.fail("Docker must not run"))

    result = sandbox.run_tests(linked, "python -m pytest", "test-image", allowed_roots=(allowed,))

    assert result["status"] == "rejected"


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
