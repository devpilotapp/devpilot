import pytest
from devpilot.intelligence.scanner import RepositoryError, scan_repository


def test_scan_detects_languages_dependencies_and_frameworks(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("from fastapi import FastAPI\nimport requests\n")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndependencies = ["fastapi>=0.1", "requests"]\n'
    )
    (tmp_path / "package.json").write_text('{"dependencies":{"react":"^19.0.0"}}')
    report = scan_repository(tmp_path)
    assert report["files_scanned"] == 3
    assert report["language_counts"]["Python"] == 1
    assert {item["name"] for item in report["dependencies"]} >= {"fastapi", "requests", "react"}
    assert "FastAPI" in report["frameworks"]
    assert report["import_graph"] == []


def test_scan_ignores_generated_and_secret_files(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "a.js").write_text("x")
    (tmp_path / ".env").write_text("API_KEY=do-not-index")
    (tmp_path / "app.py").write_text("print('ok')")
    report = scan_repository(tmp_path)
    assert [item["path"] for item in report["files"]] == ["app.py"]
    assert report["ignored_files"] >= 1


def test_scan_respects_file_count_limit(tmp_path):
    for index in range(4):
        (tmp_path / f"{index}.txt").write_text("x")
    report = scan_repository(tmp_path, max_files=2)
    assert report["files_scanned"] == 2
    assert report["truncated"] is True


def test_scan_marks_bounded_file_manifest_as_truncated(tmp_path):
    for index in range(2001):
        (tmp_path / f"{index:04}.txt").touch()

    report = scan_repository(tmp_path, max_files=3000)

    assert report["files_scanned"] == 2001
    assert report["files_reported"] == 2000
    assert report["file_list_limit"] == 2000
    assert report["file_list_truncated"] is True
    assert report["truncated"] is False


def test_rejects_non_directory(tmp_path):
    file_path = tmp_path / "not-a-repository"
    file_path.write_text("x")
    with pytest.raises(RepositoryError):
        scan_repository(file_path)


def test_does_not_follow_symlinked_directories(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("API_KEY='sensitive'\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    try:
        (repo / "linked").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation is unavailable")
    report = scan_repository(repo)
    assert report["files_scanned"] == 0
