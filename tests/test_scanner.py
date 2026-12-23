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


def test_scan_resolves_intra_package_imports(tmp_path):
    package = tmp_path / "pkg"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "a.py").write_text("import pkg.b\nfrom . import b\n")
    (package / "b.py").write_text("VALUE = 1\n")

    report = scan_repository(tmp_path)

    assert {"source": "pkg/a.py", "target": "pkg.b"} in report["import_graph"]


def test_framework_detection_ignores_unrelated_package_json_text(tmp_path):
    (tmp_path / "package.json").write_text('{"description":"notfastapi"}')

    report = scan_repository(tmp_path)

    assert "FastAPI" not in report["frameworks"]


def test_scan_ignores_generated_and_secret_files(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "a.js").write_text("x")
    (tmp_path / ".gitignore").write_text("!.env\n")
    (tmp_path / ".env").write_text("API_KEY=do-not-index")
    (tmp_path / "app.py").write_text("print('ok')")
    report = scan_repository(tmp_path)
    paths = {item["path"] for item in report["files"]}
    assert paths == {".gitignore", "app.py"}
    assert ".env" not in paths
    assert report["ignored_files"] >= 1


def test_scan_respects_root_and_nested_gitignore_rules(tmp_path):
    (tmp_path / ".gitignore").write_text("dist/\n*.log\n!logs/keep.log\n")
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "bundle.js").write_text("generated")
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "drop.log").write_text("ignored")
    (tmp_path / "logs" / "keep.log").write_text("included by negation")
    source = tmp_path / "src"
    source.mkdir()
    (source / ".gitignore").write_text("*.tmp\n!keep.tmp\n")
    (source / "drop.tmp").write_text("ignored")
    (source / "keep.tmp").write_text("included by nested negation")
    (source / "main.py").write_text("print('ok')")

    report = scan_repository(tmp_path)
    paths = {item["path"] for item in report["files"]}

    assert "dist/bundle.js" not in paths
    assert "logs/drop.log" not in paths
    assert "logs/keep.log" in paths
    assert "src/drop.tmp" not in paths
    assert "src/keep.tmp" in paths
    assert "src/main.py" in paths
    assert report["ignored_files"] >= 2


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


def test_scan_reports_directory_traversal_errors(tmp_path, monkeypatch):
    def failing_walk(path, *, topdown, followlinks, onerror):
        onerror(PermissionError("access denied"))
        yield str(path), [], []

    monkeypatch.setattr("devpilot.intelligence.scanner.os.walk", failing_walk)

    report = scan_repository(tmp_path)

    assert report["scan_errors"] == 1
    assert report["truncated"] is False


def test_scan_rechecks_allowed_repository_roots(tmp_path):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    linked = allowed / "linked"
    try:
        linked.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation is unavailable")

    with pytest.raises(RepositoryError, match="allowed repository root"):
        scan_repository(linked, allowed_roots=(allowed,))
