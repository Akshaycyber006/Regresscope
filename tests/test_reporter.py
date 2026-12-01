import json

import pytest

from regresscope.reporter import ReportGenerator


@pytest.fixture
def generator():
    return ReportGenerator()


@pytest.fixture
def sample_report():
    return {
        "project": "demo-project",
        "package": "requests",
        "candidate_version": "2.32.0",
        "comparison": {
            "regressions": ["tests/test_api.py::test_request"],
            "recovered": ["tests/test_api.py::test_recovery"],
            "unchanged_passed": ["tests/test_api.py::test_home"],
            "unchanged_failed": [],
            "new_tests": ["tests/test_new.py::test_added"],
            "removed_tests": ["tests/test_old.py::test_removed"],
        },
    }


def test_generate_json(generator, sample_report, tmp_path):
    path = generator.generate_json(
        sample_report,
        tmp_path / "report.json",
    )

    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["package"] == "requests"


def test_generate_html(generator, sample_report, tmp_path):
    path = generator.generate_html(
        sample_report,
        tmp_path / "report.html",
    )

    content = path.read_text(encoding="utf-8")

    assert "Regresscope Analysis Report" in content
    assert "requests" in content
    assert "test_request" in content


def test_html_escapes_untrusted_content(generator, tmp_path):
    report = {
        "project": "<script>alert(1)</script>",
        "package": "requests",
        "candidate_version": "2.32.0",
        "comparison": {"regressions": []},
    }

    path = generator.generate_html(report, tmp_path / "report.html")
    content = path.read_text(encoding="utf-8")

    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;" in content


def test_generate_all(generator, sample_report, tmp_path):
    paths = generator.generate_all(sample_report, tmp_path / "output")

    assert paths["json"].is_file()
    assert paths["html"].is_file()


def test_rejects_invalid_report(generator, tmp_path):
    with pytest.raises(TypeError):
        generator.generate_json([], tmp_path / "report.json")


def test_empty_comparison(generator, tmp_path):
    report = {
        "project": "demo",
        "package": "requests",
        "candidate_version": "2.32.0",
        "comparison": {},
    }

    path = generator.generate_html(report, tmp_path / "empty.html")
    assert "Regressions" in path.read_text(encoding="utf-8")


def test_html_report_lists_skips_and_import_failures(generator, tmp_path):
    report = {
        "project": "demo",
        "package": "requests",
        "candidate_version": "2.32.0",
        "comparison": {
            "regressions": [],
            "newly_skipped": ["tests/test_a.py::test_gone_quiet"],
            "collection_errors": ["tests.test_broken"],
        },
    }

    path = generator.generate_html(report, tmp_path / "report.html")
    html_text = path.read_text(encoding="utf-8")

    assert "tests/test_a.py::test_gone_quiet" in html_text
    assert "tests.test_broken" in html_text
    assert "Newly skipped: 1" in html_text
    assert "Import failures: 1" in html_text
