def test_project_repository_analysis_and_persistence(client, tmp_path, monkeypatch):
    import devpilot.api.main as api

    repo = tmp_path / "sample"
    repo.mkdir()
    (repo / "main.py").write_text("print('hello')\n")
    project = client.post("/api/v1/projects", json={"name": "Sample", "description": "demo"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    registered = client.post(
        "/api/v1/repositories", json={"project_id": project_id, "path": str(repo)}
    )
    assert registered.status_code == 201
    repository_id = registered.json()["id"]
    monkeypatch.setattr(
        api,
        "analyze_repository",
        lambda path, settings: {
            "inventory": {"files_scanned": 1, "language_counts": {"Python": 1}},
            "static_analysis": {"tool": "ruff", "status": "unavailable", "findings": []},
            "evidence": {"executed_tools": ["devpilot.repository_scanner"]},
        },
    )
    analysis = client.post("/api/v1/analyses", json={"repository_id": repository_id})
    assert analysis.status_code == 201
    analysis_id = analysis.json()["id"]
    assert (
        client.get(f"/api/v1/analyses/{analysis_id}").json()["result"]["inventory"]["files_scanned"]
        == 1
    )


def test_rejects_missing_project_and_bad_repository(client, tmp_path):
    missing = client.post("/api/v1/repositories", json={"project_id": 999, "path": str(tmp_path)})
    assert missing.status_code == 404
    project = client.post("/api/v1/projects", json={"name": "p"}).json()
    invalid = client.post(
        "/api/v1/repositories",
        json={"project_id": project["id"], "path": str(tmp_path / "missing")},
    )
    assert invalid.status_code == 422


def test_agents_and_model_status_do_not_expose_credentials(client, monkeypatch):
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", "not-for-response")
    response = client.get("/api/v1/agents")
    assert response.status_code == 200
    assert len(response.json()) == 10
    model = client.get("/api/v1/models").json()
    assert model["api_key_configured"] is True
    assert "not-for-response" not in str(model)


def test_model_analysis_requires_config_when_requested(client, tmp_path, monkeypatch):
    project = client.post("/api/v1/projects", json={"name": "p"}).json()
    repo = client.post(
        "/api/v1/repositories", json={"project_id": project["id"], "path": str(tmp_path)}
    ).json()
    monkeypatch.delenv("OPENAI_COMPAT_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_COMPAT_MODEL", raising=False)
    response = client.post(
        "/api/v1/issues/investigate",
        json={"repository_id": repo["id"], "title": "bug", "use_model": True},
    )
    assert response.status_code == 503
