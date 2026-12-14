from devpilot.agents.roles import (
    BugInvestigationAgent,
    RepairAgent,
    SecurityAgent,
    VerificationAgent,
    list_agents,
)


def test_all_ten_agents_have_distinct_names_and_responsibilities():
    agents = list_agents()
    assert len(agents) == 10
    assert len({agent["name"] for agent in agents}) == 10
    assert all(agent["responsibility"] for agent in agents)


def test_bug_investigation_ranks_matching_source(tmp_path):
    (tmp_path / "auth.py").write_text("def login(session):\n    return session.expired\n")
    result = BugInvestigationAgent().run(
        {
            "title": "expired session login crash",
            "description": "login fails",
            "inventory": {
                "root_path": str(tmp_path),
                "files": [{"path": "auth.py", "language": "Python"}],
            },
        }
    )
    assert result.data["status"] == "hypothesis_only"
    assert result.data["matches"][0]["path"] == "auth.py"


def test_repair_agent_rejects_traversal():
    result = RepairAgent().run(
        {
            "patch": "diff --git a/../../outside b/../../outside\n--- a/../../outside\n+++ b/../../outside\n@@ -1 +1 @@\n-x\n+y\n"
        }
    )
    assert result.status == "rejected"
    assert result.data["applied"] is False


def test_repair_agent_never_applies_patch():
    result = RepairAgent().run(
        {"patch": "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-x\n+y\n"}
    )
    assert result.status == "path_checked"
    assert result.data["applied"] is False


def test_security_agent_redacts_match(tmp_path):
    (tmp_path / "app.py").write_text('api_key = "abcdefghijklmnop123456"\n')
    result = SecurityAgent().run(
        {
            "inventory": {
                "root_path": str(tmp_path),
                "files": [{"path": "app.py", "size_bytes": 50, "language": "Python"}],
            }
        }
    )
    assert result.data["findings"]
    assert "abcdefghijklmnop123456" not in str(result.data)
    assert "[REDACTED]" in str(result.data)


def test_verification_does_not_invent_passed_checks():
    result = VerificationAgent().run({"static_analysis": {"status": "unavailable"}})
    assert result.data["test_execution_status"] == "not_run"
    assert result.data["static_analysis_status"] == "unavailable"
