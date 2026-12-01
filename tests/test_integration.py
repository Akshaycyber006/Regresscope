import json

from regresscope.attribution import RegressionAttributor
from regresscope.comparator import ResultComparator
from regresscope.ledger import EvidenceLedger
from regresscope.reporter import ReportGenerator


def test_complete_analysis_flow(tmp_path):
    # Step 1: Simulated baseline and candidate test results.
    baseline_results = {
        "tests/test_api.py::test_request": "passed",
        "tests/test_api.py::test_home": "passed",
        "tests/test_api.py::test_login": "failed",
    }

    candidate_results = {
        "tests/test_api.py::test_request": "failed",
        "tests/test_api.py::test_home": "passed",
        "tests/test_api.py::test_login": "passed",
        "tests/test_api.py::test_new": "passed",
    }

    # Step 2: Compare test outcomes.
    comparison = ResultComparator().compare(
        baseline_results,
        candidate_results,
    )

    comparison_data = comparison.to_dict()

    assert comparison_data["regressions"] == ["tests/test_api.py::test_request"]

    assert comparison_data["recovered"] == ["tests/test_api.py::test_login"]

    # Step 3: Compare dependency snapshots.
    baseline_packages = {
        "requests": {"version": "2.31.0"},
        "urllib3": {"version": "1.26.18"},
    }

    candidate_packages = {
        "requests": {"version": "2.32.0"},
        "urllib3": {"version": "2.0.7"},
    }

    attribution = RegressionAttributor().attribute(
        comparison_data,
        baseline_packages,
        candidate_packages,
    )

    assert attribution["causation_established"] is False
    assert len(attribution["dependency_changes"]) == 2

    # Step 4: Create an evidence ledger.
    ledger = EvidenceLedger(run_id="integration-test-001")

    for finding in attribution["regression_findings"]:
        ledger.add_finding(
            test_id=finding["test"],
            evidence=finding["evidence"],
            counter_evidence=finding["counter_evidence"],
            unknowns=["Controlled package-by-package experiment not performed"],
            possible_contributors=finding["possible_contributors"],
        )

    ledger_path = ledger.save(tmp_path / "evidence" / "ledger.json")

    assert ledger_path.is_file()

    # Step 5: Build a combined report.
    report = {
        "project": "integration-demo",
        "package": "requests",
        "candidate_version": "2.32.0",
        "baseline": {
            "tests": baseline_results,
            "packages": baseline_packages,
        },
        "candidate": {
            "tests": candidate_results,
            "packages": candidate_packages,
        },
        "comparison": comparison_data,
        "attribution": attribution,
        "evidence_ledger": str(ledger_path),
    }

    # Step 6: Generate JSON and HTML reports.
    paths = ReportGenerator().generate_all(
        report,
        tmp_path / "reports",
    )

    assert paths["json"].is_file()
    assert paths["html"].is_file()

    saved_report = json.loads(paths["json"].read_text(encoding="utf-8"))

    assert saved_report["comparison"]["regressions"]
    assert saved_report["attribution"]["causation_established"] is False


def test_analysis_with_no_regressions(tmp_path):
    baseline = {
        "test_one": "passed",
        "test_two": "passed",
    }

    candidate = {
        "test_one": "passed",
        "test_two": "passed",
    }

    comparison = ResultComparator().compare(baseline, candidate)

    assert comparison.regression_count == 0
    assert comparison.recovered_count == 0

    attribution = RegressionAttributor().attribute(
        comparison.to_dict(),
        {"requests": {"version": "2.31.0"}},
        {"requests": {"version": "2.32.0"}},
    )

    assert attribution["regression_findings"] == []


def test_analysis_with_multiple_regressions():
    baseline = {
        "test_one": "passed",
        "test_two": "passed",
        "test_three": "passed",
    }

    candidate = {
        "test_one": "failed",
        "test_two": "error",
        "test_three": "passed",
    }

    comparison = ResultComparator().compare(baseline, candidate)

    assert len(comparison.regressions) == 2


def test_ledger_can_be_reloaded_after_analysis(tmp_path):
    ledger = EvidenceLedger(run_id="reload-test")

    ledger.add_finding(
        "test_api",
        ["Candidate test failed"],
        ["Failure could be intermittent"],
        ["No controlled experiment performed"],
    )

    path = ledger.save(tmp_path / "ledger.json")
    loaded = EvidenceLedger.load(path)

    assert loaded.run_id == "reload-test"
    assert len(loaded.findings) == 1


def test_report_files_are_valid(tmp_path):
    report = {
        "project": "demo",
        "package": "requests",
        "candidate_version": "2.32.0",
        "comparison": {
            "regressions": [],
            "recovered": [],
            "unchanged_passed": ["test_one"],
            "new_tests": [],
            "removed_tests": [],
        },
    }

    paths = ReportGenerator().generate_all(
        report,
        tmp_path / "output",
    )

    assert paths["json"].suffix == ".json"
    assert paths["html"].suffix == ".html"

    json.loads(paths["json"].read_text(encoding="utf-8"))
