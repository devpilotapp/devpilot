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


def test_model_status_rejects_an_unsafe_provider_url(client, monkeypatch):
    monkeypatch.setenv("OPENAI_COMPAT_BASE_URL", "http://example.com/v1")
    monkeypatch.setenv("OPENAI_COMPAT_MODEL", "test-model")

    response = client.get("/api/v1/models")

    assert response.status_code == 200
    assert response.json()["configured"] is False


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


def test_repository_registration_rejects_paths_outside_allowed_root(client, tmp_path):
    import tempfile

    project = client.post("/api/v1/projects", json={"name": "p"}).json()
    with tempfile.TemporaryDirectory() as outside_root:
        response = client.post(
            "/api/v1/repositories",
            json={"project_id": project["id"], "path": outside_root},
        )
    assert response.status_code == 422
    assert "allowed repository root" in response.json()["detail"]


def test_analysis_rechecks_allowed_root_after_repository_path_changes(
    client, tmp_path, monkeypatch
):
    from pathlib import Path

    import devpilot.api.main as api
    import pytest
    from devpilot.intelligence.analysis import analyze_repository

    repository_path = tmp_path / "sample"
    repository_path.mkdir()
    outside_path = tmp_path.parent / f"{tmp_path.name}-outside"
    outside_path.mkdir()
    project = client.post("/api/v1/projects", json={"name": "p"}).json()
    repository = client.post(
        "/api/v1/repositories",
        json={"project_id": project["id"], "path": str(repository_path)},
    ).json()

    def swap_before_analysis(path, settings):
        path = Path(path)
        path.rename(tmp_path / "moved-repository")
        try:
            path.symlink_to(outside_path, target_is_directory=True)
        except OSError:
            pytest.skip("Symlink creation is unavailable")
        return analyze_repository(path, settings)

    monkeypatch.setattr(api, "analyze_repository", swap_before_analysis)

    response = client.post("/api/v1/analyses", json={"repository_id": repository["id"]})

    assert response.status_code == 422
    assert "allowed repository root" in response.json()["detail"]


def test_model_transport_failure_returns_bad_gateway(client, tmp_path, monkeypatch):
    import devpilot.api.main as api
    import httpx

    project = client.post("/api/v1/projects", json={"name": "p"}).json()
    repo = client.post(
        "/api/v1/repositories", json={"project_id": project["id"], "path": str(tmp_path)}
    ).json()

    class FailingGateway:
        configured = True

        async def complete(self, system, user):
            raise httpx.ConnectError("provider unreachable")

    monkeypatch.setattr(api, "OpenAICompatibleGateway", FailingGateway)
    response = client.post(
        "/api/v1/issues/investigate",
        json={"repository_id": repo["id"], "title": "bug", "use_model": True},
    )
    assert response.status_code == 502
    assert response.json()["detail"] == "Model provider request failed"


def test_github_transport_failures_return_bad_gateway(client, monkeypatch):
    import devpilot.api.main as api
    import httpx

    class FailingGitHubClient:
        async def _fail(self, *args, **kwargs):
            raise httpx.ConnectError("GitHub unreachable")

        repository = _fail
        issues = _fail
        pull_requests = _fail

    monkeypatch.setattr(api, "GitHubClient", FailingGitHubClient)
    for path in (
        "/api/v1/github/repos/example/project",
        "/api/v1/github/repos/example/project/issues",
        "/api/v1/github/repos/example/project/pulls",
    ):
        response = client.get(path)
        assert response.status_code == 502
        assert response.json()["detail"] == "GitHub API request failed"


def test_github_shape_failures_return_bad_gateway(client, monkeypatch):
    import devpilot.api.main as api
    from devpilot.services.github_client import GitHubResponseError

    class MalformedGitHubClient:
        async def _fail(self, *args, **kwargs):
            raise GitHubResponseError("unexpected JSON shape")

        repository = _fail
        issues = _fail
        pull_requests = _fail

    monkeypatch.setattr(api, "GitHubClient", MalformedGitHubClient)
    response = client.get("/api/v1/github/repos/example/project/issues")

    assert response.status_code == 502
    assert response.json()["detail"] == "GitHub API returned an unexpected response"


def test_test_run_routes_match_openapi_contract(client):
    schema = client.get("/openapi.json").json()

    assert set(schema["paths"]["/api/v1/tests"]) == {"get"}
    assert set(schema["paths"]["/api/v1/tests/run"]) == {"post"}
