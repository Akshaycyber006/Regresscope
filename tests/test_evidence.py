import pytest

from regresscope.evidence import JUnitParser


def test_parse_junit_report(tmp_path):
    report = tmp_path / "report.xml"

    report.write_text(
        """<?xml version="1.0"?>
        <testsuite tests="4">
            <testcase classname="TestLogin" name="test_success"/>
            <testcase classname="TestLogin" name="test_failure">
                <failure message="Assertion failed"/>
            </testcase>
            <testcase classname="TestLogin" name="test_error">
                <error message="Runtime error"/>
            </testcase>
            <testcase classname="TestLogin" name="test_skip">
                <skipped message="Not supported"/>
            </testcase>
        </testsuite>
        """,
        encoding="utf-8",
    )

    results = JUnitParser().parse(report)

    assert results["TestLogin::test_success"] == "passed"
    assert results["TestLogin::test_failure"] == "failed"
    assert results["TestLogin::test_error"] == "error"
    assert results["TestLogin::test_skip"] == "skipped"


def test_missing_report(tmp_path):
    parser = JUnitParser()

    with pytest.raises(FileNotFoundError):
        parser.parse(tmp_path / "missing.xml")


def test_parse_nested_test_suites(tmp_path):
    report = tmp_path / "nested.xml"

    report.write_text(
        """<testsuites>
            <testsuite name="outer">
                <testsuite name="inner">
                    <testcase classname="TestMath" name="test_add"/>
                </testsuite>
            </testsuite>
        </testsuites>
        """,
        encoding="utf-8",
    )

    results = JUnitParser().parse(report)

    assert results == {"TestMath::test_add": "passed"}


def test_empty_report(tmp_path):
    report = tmp_path / "empty.xml"

    report.write_text("<testsuite tests='0'></testsuite>", encoding="utf-8")

    results = JUnitParser().parse(report)

    assert results == {}


def test_malformed_report_gives_clear_error(tmp_path):
    import pytest

    from regresscope.evidence import JUnitParser

    bad = tmp_path / "bad.xml"
    bad.write_text("<testsuites><testcase")

    with pytest.raises(ValueError, match="Invalid JUnit report"):
        JUnitParser().parse(bad)
