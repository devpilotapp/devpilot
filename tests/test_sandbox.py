from devpilot.services import sandbox


def test_sandbox_refuses_arbitrary_command(tmp_path):
    result = sandbox.run_tests(tmp_path, "bash -c 'rm -rf .'", "test-image")
    assert result["status"] == "rejected"


def test_sandbox_never_falls_back_to_host_when_docker_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: None)
    result = sandbox.run_tests(tmp_path, "python -m pytest", "test-image")
    assert result["status"] == "unavailable"
    assert "no tests were executed" in result["output"]
