from devpilot.intelligence.static_analysis import run_ruff


def test_ruff_reports_a_real_lint_finding(tmp_path):
    (tmp_path / "unused.PY").write_text("import os\n", encoding="utf-8")
    inventory = {"files": [{"path": "unused.PY"}], "language_counts": {"Python": 1}}

    result = run_ruff(tmp_path, inventory, timeout_seconds=10)

    assert result["status"] == "completed"
    assert result["ruleset"] == ["E4", "E7", "E9", "F4", "F5", "F6", "F7", "F8"]
    assert result["files_checked"] == 1
    assert any(finding["code"] == "F401" for finding in result["findings"])
    assert result["scope"]["complete"] is True


def test_ruff_is_found_in_active_python_environment_when_not_on_path(tmp_path, monkeypatch):
    import devpilot.intelligence.static_analysis as static_analysis

    monkeypatch.setattr(static_analysis.shutil, "which", lambda _name: None)
    (tmp_path / "unused.py").write_text("import os\n", encoding="utf-8")
    result = static_analysis.run_ruff(
        tmp_path,
        {"files": [{"path": "unused.py"}], "language_counts": {"Python": 1}},
        timeout_seconds=10,
    )

    assert result["status"] == "completed"
    assert any(finding["code"] == "F401" for finding in result["findings"])


def test_ruff_discloses_python_files_missing_from_bounded_manifest(tmp_path):
    result = run_ruff(
        tmp_path,
        {
            "files": [],
            "language_counts": {"Python": 3},
            "file_list_truncated": True,
        },
    )

    assert result["status"] == "skipped"
    assert result["scope"]["python_files_selected"] == 0
    assert result["scope"]["python_files_observed"] == 3
    assert result["scope"]["complete"] is False


def test_ruff_marks_scope_incomplete_when_inventory_has_scan_errors(tmp_path):
    result = run_ruff(
        tmp_path,
        {
            "files": [],
            "language_counts": {"Python": 0},
            "scan_errors": 1,
        },
    )

    assert result["scope"]["scan_errors"] == 1
    assert result["scope"]["complete"] is False


def test_ruff_execution_error_is_not_reported_as_completed(tmp_path, monkeypatch):
    import subprocess

    import devpilot.intelligence.static_analysis as static_analysis

    monkeypatch.setattr(static_analysis, "_ruff_command", lambda: ["ruff"])
    monkeypatch.setattr(
        static_analysis.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 2, stdout="", stderr="execution failure"
        ),
    )
    result = static_analysis.run_ruff(
        tmp_path,
        {"files": [{"path": "broken.py"}], "language_counts": {"Python": 1}},
    )

    assert result["status"] == "error"
    assert result["exit_code"] == 2
