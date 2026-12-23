from devpilot.intelligence.quality import analyze_code_quality


def test_quality_report_counts_metrics_and_redacts_credential_values(tmp_path):
    source = tmp_path / "app.py"
    body = [
        "# TODO: schedule cleanup",
        "class Service:",
        "    def inspect(self, value):",
    ]
    body.extend(f"        if value == {index}: pass" for index in range(10))
    body.extend(
        [
            "        return value",
            "# FIXME: revisit this",
            'TOKEN = "ghp_' + "A" * 36 + '"',
            'PASSWORD = "' + "B" * 24 + '"',
        ]
    )
    source.write_text("\n".join(body) + "\n", encoding="utf-8")
    inventory = {
        "files": [{"path": "app.py", "size_bytes": source.stat().st_size}],
        "files_scanned": 1,
        "dependencies": [
            {"name": "exact", "constraint": "==1.2.3"},
            {"name": "range", "constraint": ">=1.0"},
            {"name": "semver_range", "constraint": ">=1.2.3"},
            {"name": "tilde_range", "constraint": "~1.2.3"},
            {"name": "npm_exact", "constraint": "1.2.3", "source": "package.json"},
            {"name": "loose", "constraint": ""},
        ],
    }

    report = analyze_code_quality(tmp_path, inventory)

    assert report["status"] == "complete"
    assert report["metrics"]["source_files"] == 1
    assert report["metrics"]["total_lines"] == len(body)
    assert report["metrics"]["python_functions"] == 1
    assert report["metrics"]["python_classes"] == 1
    assert report["complexity_hotspots"][0]["function"] == "inspect"
    assert report["complexity_hotspots"][0]["complexity"] >= 10
    assert report["debt_markers"]["TODO"] == 1
    assert report["debt_markers"]["FIXME"] == 1
    assert report["dependency_summary"] == {
        "detected": 6,
        "exact_pins": 2,
        "ranged_constraints": 3,
        "unconstrained": 1,
    }
    security_findings = [item for item in report["findings"] if item["category"] == "security"]
    assert len(security_findings) == 2
    assert all("redacted" in item["message"] for item in security_findings)
    assert "ghp_" not in str(report)
    assert "A" * 36 not in str(report)
    assert "B" * 24 not in str(report)


def test_quality_report_marks_partial_coverage_and_skips_oversized_files(tmp_path):
    large = tmp_path / "large.py"
    large.write_text("x" * 40, encoding="utf-8")
    valid = tmp_path / "valid.py"
    valid.write_text("value = 1\n", encoding="utf-8")
    inventory = {
        "files": [
            {"path": "large.py", "size_bytes": large.stat().st_size},
            {"path": "valid.py", "size_bytes": valid.stat().st_size},
        ],
        "files_scanned": 2,
        "dependencies": [],
    }

    from devpilot.intelligence import quality

    original_limit = quality.MAX_INSIGHT_FILE_BYTES
    quality.MAX_INSIGHT_FILE_BYTES = 20
    try:
        report = analyze_code_quality(tmp_path, inventory)
    finally:
        quality.MAX_INSIGHT_FILE_BYTES = original_limit

    assert report["status"] == "partial"
    assert report["coverage"]["files_analyzed"] == 1
    assert report["coverage"]["oversized_files_skipped"] == 1
    assert report["metrics"]["total_lines"] == 1


def test_quality_report_handles_syntax_errors_without_claiming_complete_parse(tmp_path):
    source = tmp_path / "broken.py"
    source.write_text("def broken(:\n", encoding="utf-8")
    report = analyze_code_quality(
        tmp_path,
        {
            "files": [{"path": "broken.py", "size_bytes": source.stat().st_size}],
            "files_scanned": 1,
            "dependencies": [],
        },
    )

    assert report["metrics"]["python_parse_errors"] == 1
    assert report["status"] == "partial"
    assert report["coverage"]["files_analyzed"] == 1


def test_quality_prioritizes_security_findings_and_reports_truncation(tmp_path, monkeypatch):
    from devpilot.intelligence import quality

    monkeypatch.setattr(quality, "MAX_FINDINGS", 2)
    source = tmp_path / "app.py"
    source.write_text("# TODO\n# TODO\n# TODO\nTOKEN = 'ghp_" + "A" * 36 + "'\n")
    report = analyze_code_quality(
        tmp_path,
        {"files": [{"path": "app.py", "size_bytes": source.stat().st_size}], "files_scanned": 1},
    )

    assert report["findings_truncated"] is True
    assert len(report["findings"]) == 2
    assert report["findings"][0]["category"] == "security"
    assert "A" * 36 not in str(report)


def test_quality_marks_inventory_scan_errors_partial(tmp_path):
    report = analyze_code_quality(tmp_path, {"files": [], "files_scanned": 0, "scan_errors": 1})

    assert report["status"] == "partial"
    assert report["coverage"]["inventory_incomplete"] is True
