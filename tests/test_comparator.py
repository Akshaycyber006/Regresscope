import pytest

from regresscope.comparator import ResultComparator


def test_detect_regression():
    baseline = {"test_login": "passed"}

    candidate = {"test_login": "failed"}

    result = ResultComparator().compare(baseline, candidate)

    assert result.regressions == ["test_login"]
    assert result.has_regressions is True


def test_detect_recovered_test():
    baseline = {"test_payment": "failed"}

    candidate = {"test_payment": "passed"}

    result = ResultComparator().compare(baseline, candidate)

    assert result.recovered == ["test_payment"]


def test_unchanged_tests():
    baseline = {"test_login": "passed", "test_payment": "failed"}

    candidate = {"test_login": "passed", "test_payment": "failed"}

    result = ResultComparator().compare(baseline, candidate)

    assert result.unchanged_passed == ["test_login"]
    assert result.unchanged_failed == ["test_payment"]


def test_detect_new_test():
    baseline = {"test_login": "passed"}

    candidate = {"test_login": "passed", "test_profile": "passed"}

    result = ResultComparator().compare(baseline, candidate)

    assert result.new_tests == ["test_profile"]


def test_detect_removed_test():
    baseline = {"test_login": "passed", "test_profile": "passed"}

    candidate = {"test_login": "passed"}

    result = ResultComparator().compare(baseline, candidate)

    assert result.removed_tests == ["test_profile"]


def test_reject_invalid_status():
    baseline = {"test_login": "unknown"}

    candidate = {"test_login": "passed"}

    with pytest.raises(ValueError):
        ResultComparator().compare(baseline, candidate)


def test_reject_non_dictionary():
    with pytest.raises(TypeError):
        ResultComparator().compare([], {})


def test_passed_to_skipped_is_reported():
    result = ResultComparator().compare(
        {"a::t1": "passed", "a::t2": "passed"},
        {"a::t1": "skipped", "a::t2": "passed"},
    )

    assert result.newly_skipped == ["a::t1"]
    assert result.unchanged_passed == ["a::t2"]


def test_broken_import_is_a_regression_not_removed_tests():
    # What pytest's JUnit output looks like when a test module cannot be
    # imported: its tests vanish and one "error" entry without "::" appears.
    baseline = {
        "tests.test_a::test_one": "passed",
        "tests.test_a::test_two": "passed",
        "tests.test_b::test_ok": "passed",
    }
    candidate = {
        "tests.test_a": "error",
        "tests.test_b::test_ok": "passed",
    }

    result = ResultComparator().compare(baseline, candidate)

    assert result.collection_errors == ["tests.test_a"]
    assert result.regressions == [
        "tests.test_a::test_one",
        "tests.test_a::test_two",
    ]
    assert result.removed_tests == []
    assert result.new_tests == []
    assert result.has_regressions is True


def test_broken_import_covers_class_based_tests():
    result = ResultComparator().compare(
        {"tests.test_a.TestX::test_y": "passed"},
        {"tests.test_a": "error"},
    )

    assert result.regressions == ["tests.test_a.TestX::test_y"]


def test_genuinely_removed_test_is_not_a_regression():
    result = ResultComparator().compare(
        {"a::t1": "passed", "a::t2": "passed"},
        {"a::t1": "passed"},
    )

    assert result.removed_tests == ["a::t2"]
    assert result.regressions == []
    assert result.has_regressions is False


def test_collection_error_present_in_both_runs_is_not_new():
    result = ResultComparator().compare(
        {"tests.test_a": "error"},
        {"tests.test_a": "error"},
    )

    assert result.collection_errors == []
    assert result.unchanged_failed == ["tests.test_a"]
    assert result.has_regressions is False
