from devpilot.intelligence.static_analysis import run_ruff


def test_ruff_reports_a_real_lint_finding(tmp_path):
    (tmp_path / "unused.py").write_text("import os\n", encoding="utf-8")
    inventory = {"files": [{"path": "unused.py"}]}

    result = run_ruff(tmp_path, inventory, timeout_seconds=10)

    assert result["status"] == "completed"
    assert result["ruleset"] == ["E4", "E7", "E9", "F4", "F5", "F6", "F7", "F8"]
    assert result["files_checked"] == 1
    assert any(finding["code"] == "F401" for finding in result["findings"])
