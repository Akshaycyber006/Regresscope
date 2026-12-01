import pytest

from regresscope.attribution import RegressionAttributor


@pytest.fixture
def attributor():
    return RegressionAttributor()


@pytest.fixture
def baseline():
    return {
        "requests": {"version": "2.31.0"},
        "urllib3": {"version": "1.26.18"},
        "certifi": {"version": "2024.2.2"},
    }


@pytest.fixture
def candidate():
    return {
        "requests": {"version": "2.32.0"},
        "urllib3": {"version": "2.0.7"},
        "certifi": {"version": "2024.2.2"},
        "charset-normalizer": {"version": "3.3.2"},
    }


def test_detects_upgrades(attributor, baseline, candidate):
    changes = attributor.compare_dependencies(baseline, candidate)

    upgrades = {item["package"] for item in changes if item["change"] == "upgraded"}

    assert upgrades == {"requests", "urllib3"}


def test_detects_added_dependency(attributor, baseline, candidate):
    changes = attributor.compare_dependencies(baseline, candidate)

    added = [item for item in changes if item["change"] == "added"]

    assert len(added) == 1
    assert added[0]["package"] == "charset-normalizer"


def test_detects_removed_dependency(attributor):
    changes = attributor.compare_dependencies(
        {"requests": {"version": "2.31.0"}},
        {},
    )

    assert changes[0]["change"] == "removed"


def test_unchanged_dependencies_are_ignored(attributor):
    changes = attributor.compare_dependencies(
        {"requests": {"version": "2.31.0"}},
        {"requests": {"version": "2.31.0"}},
    )

    assert changes == []


def test_detects_downgrade(attributor):
    changes = attributor.compare_dependencies(
        {"requests": {"version": "2.32.0"}},
        {"requests": {"version": "2.31.0"}},
    )

    assert changes[0]["change"] == "downgraded"


def test_attributes_regression_to_changed_packages(attributor, baseline, candidate):
    comparison = {"regressions": ["tests/test_api.py::test_request"]}

    result = attributor.attribute(comparison, baseline, candidate)

    assert len(result["regression_findings"]) == 1
    assert len(result["regression_findings"][0]["possible_contributors"]) == 3
    assert result["causation_established"] is False


def test_no_regressions_produces_no_findings(attributor):
    result = attributor.attribute(
        {"regressions": []},
        {},
        {},
    )

    assert result["regression_findings"] == []


def test_rejects_invalid_comparison(attributor):
    with pytest.raises(TypeError):
        attributor.attribute([], {}, {})


def test_rejects_invalid_snapshot(attributor):
    with pytest.raises(TypeError):
        attributor.compare_dependencies([], {})


def test_rejects_missing_version(attributor):
    with pytest.raises(ValueError):
        attributor.compare_dependencies(
            {"requests": {}},
            {},
        )
