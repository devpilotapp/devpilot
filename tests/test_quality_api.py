def _register_repository(client, tmp_path, name="repo"):
    root = tmp_path / name
    root.mkdir()
    project = client.post("/api/v1/projects", json={"name": name}).json()
    repository = client.post(
        "/api/v1/repositories", json={"project_id": project["id"], "path": str(root)}
    ).json()
    return repository


def test_real_analysis_persists_quality_insights(client, tmp_path):
    repository = _register_repository(client, tmp_path, "quality-repo")
    source = tmp_path / "quality-repo" / "app.py"
    source.write_text(
        "# TODO: revisit this\ndef greet(name):\n    return f'hello {name}'\n", encoding="utf-8"
    )

    response = client.post("/api/v1/analyses", json={"repository_id": repository["id"]})

    assert response.status_code == 201
    analysis = response.json()
    quality = analysis["result"]["code_quality"]
    assert quality["metrics"]["source_files"] == 1
    assert quality["debt_markers"]["TODO"] == 1
    assert quality["status"] == "complete"
    assert client.get(f"/api/v1/analyses/{analysis['id']}/insights").json()["status"] == "complete"


def test_quality_insights_and_filterable_findings_routes(client, tmp_path, monkeypatch):
    import devpilot.api.main as api

    repository = _register_repository(client, tmp_path)
    fake_report = {
        "inventory": {"files_scanned": 1},
        "static_analysis": {
            "findings": [{"code": "F401", "message": "unused import", "path": "app.py", "row": 1}]
        },
        "code_quality": {
            "status": "complete",
            "metrics": {"total_lines": 7},
            "findings": [
                {
                    "category": "security",
                    "severity": "high",
                    "rule": "github_token",
                    "path": "app.py",
                    "line": 2,
                    "message": "Potential credential pattern detected; matched value is redacted.",
                },
                {
                    "category": "backlog",
                    "severity": "info",
                    "rule": "todo",
                    "path": "app.py",
                    "line": 3,
                    "message": "TODO marker found; source text is omitted.",
                },
            ],
        },
    }
    monkeypatch.setattr(api, "analyze_repository", lambda path, settings: fake_report)

    created = client.post("/api/v1/analyses", json={"repository_id": repository["id"]})
    analysis_id = created.json()["id"]
    insights = client.get(f"/api/v1/analyses/{analysis_id}/insights")
    filtered = client.get(
        f"/api/v1/analyses/{analysis_id}/findings?category=security&severity=high"
    )
    limited = client.get(f"/api/v1/analyses/{analysis_id}/findings?limit=1")

    assert created.status_code == 201
    assert insights.json()["metrics"]["total_lines"] == 7
    assert filtered.json()["total"] == 1
    assert filtered.json()["findings"][0]["rule"] == "github_token"
    assert limited.json()["returned"] == 1
    assert limited.json()["truncated"] is True
    assert client.get("/api/v1/analyses/999/insights").status_code == 404
    assert client.get("/api/v1/analyses/999/findings").status_code == 404


def test_repository_comparison_requires_two_runs_and_reports_deltas(client, tmp_path):
    repository = _register_repository(client, tmp_path)
    db = client.app.state.database
    first = {
        "inventory": {
            "files_scanned": 1,
            "files": [{"path": "old.py", "size_bytes": 4}],
            "language_counts": {"Python": 1},
            "dependencies": [],
        },
        "static_analysis": {"findings": []},
        "code_quality": {"findings": [], "metrics": {"total_lines": 4}},
    }
    second = {
        "inventory": {
            "files_scanned": 2,
            "files": [
                {"path": "new.py", "size_bytes": 8},
                {"path": "old.py", "size_bytes": 6},
            ],
            "language_counts": {"Python": 2},
            "dependencies": [],
        },
        "static_analysis": {"findings": [{"code": "F401"}]},
        "code_quality": {"findings": [{"category": "backlog"}], "metrics": {"total_lines": 9}},
    }

    db.create_analysis(repository["id"], first)
    assert client.get(f"/api/v1/repositories/{repository['id']}/compare").status_code == 409
    db.create_analysis(repository["id"], second)

    response = client.get(f"/api/v1/repositories/{repository['id']}/compare")

    assert response.status_code == 200
    assert response.json()["files"]["delta"] == 1
    assert response.json()["files"]["added"] == ["new.py"]
    assert response.json()["files"]["modified_size"] == ["old.py"]
    assert response.json()["findings"]["static_delta"] == 1
    assert response.json()["findings"]["quality_delta"] == 1
    assert client.get("/api/v1/repositories/999/compare").status_code == 404
