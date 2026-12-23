from devpilot.intelligence.comparison import compare_analyses


def test_compare_analyses_reports_file_dependency_language_and_finding_deltas():
    previous = {
        "id": 3,
        "result": {
            "inventory": {
                "files_scanned": 2,
                "files": [
                    {"path": "src/keep.py", "size_bytes": 10},
                    {"path": "src/remove.py", "size_bytes": 4},
                ],
                "language_counts": {"Python": 2},
                "dependencies": [
                    {"name": "alpha", "constraint": "==1.0", "source": "pyproject.toml"},
                    {"name": "gone", "constraint": "", "source": "requirements.txt"},
                ],
            },
            "static_analysis": {"findings": [{"code": "F401"}]},
            "code_quality": {
                "findings": [{"category": "backlog"}],
                "metrics": {"source_files": 2, "total_lines": 20, "python_functions": 1},
            },
        },
    }
    current = {
        "id": 4,
        "result": {
            "inventory": {
                "files_scanned": 3,
                "files": [
                    {"path": "src/keep.py", "size_bytes": 15},
                    {"path": "src/new.py", "size_bytes": 5},
                ],
                "language_counts": {"Python": 2, "JavaScript": 1},
                "dependencies": [
                    {"name": "alpha", "constraint": "==2.0", "source": "pyproject.toml"},
                    {"name": "added", "constraint": "^1.0", "source": "package.json"},
                ],
            },
            "static_analysis": {"findings": []},
            "code_quality": {
                "findings": [],
                "metrics": {"source_files": 3, "total_lines": 30, "python_functions": 2},
            },
        },
    }

    report = compare_analyses(previous, current)

    assert (report["previous_analysis_id"], report["current_analysis_id"]) == (3, 4)
    assert report["files"]["delta"] == 1
    assert report["files"]["added"] == ["src/new.py"]
    assert report["files"]["removed"] == ["src/remove.py"]
    assert report["files"]["modified_size"] == ["src/keep.py"]
    assert report["language_deltas"] == {"JavaScript": 1}
    assert report["dependencies"]["added"][0]["name"] == "added"
    assert report["dependencies"]["removed"][0]["name"] == "gone"
    assert report["dependencies"]["changed"][0]["after"]["constraint"] == "==2.0"
    assert report["findings"]["static_delta"] == -1
    assert report["findings"]["quality_delta"] == -1
    assert report["quality_metric_deltas"]["total_lines"] == 10
    assert report["quality_comparable"] is True


def test_old_analysis_quality_metrics_are_not_comparable():
    previous = {"id": 1, "result": {"inventory": {}, "static_analysis": {}}}
    current = {
        "id": 2,
        "result": {"inventory": {}, "code_quality": {"metrics": {"total_lines": 4}}},
    }

    report = compare_analyses(previous, current)

    assert report["quality_comparable"] is False
