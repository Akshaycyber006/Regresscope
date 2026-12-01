import json

import pytest

from regresscope.ledger import EvidenceLedger


def test_ledger_initialization():
    ledger = EvidenceLedger(run_id="test-run-001")

    assert ledger.run_id == "test-run-001"
    assert ledger.findings == []


def test_add_finding():
    ledger = EvidenceLedger()

    finding = ledger.add_finding(
        test_id="tests/test_api.py::test_request",
        evidence=["Test passed in baseline but failed in candidate"],
        counter_evidence=["Failure may be intermittent"],
        unknowns=["No package-by-package experiment performed"],
        possible_contributors=[{"package": "requests", "change": "upgraded"}],
    )

    assert finding["status"] == "unconfirmed"
    assert finding["test_id"] == "tests/test_api.py::test_request"
    assert len(ledger.findings) == 1


def test_rejects_empty_test_id():
    ledger = EvidenceLedger()

    with pytest.raises(ValueError):
        ledger.add_finding("", ["Evidence"])


def test_rejects_invalid_evidence():
    ledger = EvidenceLedger()

    with pytest.raises(ValueError):
        ledger.add_finding("test_example", [""])


def test_rejects_non_list_evidence():
    ledger = EvidenceLedger()

    with pytest.raises(TypeError):
        ledger.add_finding("test_example", "not a list")


def test_rejects_invalid_contributor():
    ledger = EvidenceLedger()

    with pytest.raises(ValueError):
        ledger.add_finding(
            "test_example",
            ["Observed failure"],
            possible_contributors=["requests"],
        )


def test_save_and_load(tmp_path):
    ledger = EvidenceLedger(run_id="test-run-002")

    ledger.add_finding(
        "tests/test_api.py::test_request",
        ["Candidate test failed"],
        ["Failure may be unrelated"],
        ["Controlled experiment not performed"],
    )

    destination = tmp_path / "ledger.json"
    ledger.save(destination)

    loaded = EvidenceLedger.load(destination)

    assert loaded.run_id == ledger.run_id
    assert loaded.findings == ledger.findings


def test_load_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        EvidenceLedger.load(tmp_path / "missing.json")


def test_load_invalid_json(tmp_path):
    file = tmp_path / "broken.json"
    file.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(ValueError):
        EvidenceLedger.load(file)


def test_load_rejects_wrong_finding_count(tmp_path):
    file = tmp_path / "ledger.json"
    file.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "run_id": "test-run",
                "created_at": "2026-11-30T00:00:00+00:00",
                "finding_count": 2,
                "findings": [],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="finding_count"):
        EvidenceLedger.load(file)
