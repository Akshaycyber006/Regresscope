import pytest

from regresscope.pipeline import AnalysisPipeline


def test_pipeline_initialization(tmp_path):
    pipeline = AnalysisPipeline(
        project_path=tmp_path, workspace=tmp_path / ".regresscope"
    )

    assert pipeline.project_path == tmp_path.resolve()
    assert pipeline.workspace == (tmp_path / ".regresscope").resolve()


def test_pipeline_rejects_missing_project(tmp_path):
    pipeline = AnalysisPipeline(
        project_path=tmp_path / "missing", workspace=tmp_path / ".regresscope"
    )

    with pytest.raises(NotADirectoryError):
        pipeline.analyze("requests", "2.32.0")


def test_pipeline_rejects_empty_package(tmp_path):
    pipeline = AnalysisPipeline(
        project_path=tmp_path, workspace=tmp_path / ".regresscope"
    )

    with pytest.raises(ValueError):
        pipeline.analyze("", "2.32.0")


# ---------------------------------------------------------------------------
# Regression tests for pipeline bugs (error handling, validation, cleanup)
# ---------------------------------------------------------------------------

import subprocess  # noqa: E402
import sys  # noqa: E402
from types import SimpleNamespace  # noqa: E402


def _env(name="baseline"):
    return SimpleNamespace(name=name, python_path=sys.executable, success=True)


def _make_pipeline(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    return project, AnalysisPipeline(project, tmp_path / ".regresscope")


def test_collection_error_does_not_hide_other_tests(tmp_path):
    """One broken module must not stop the rest of the suite from running."""
    project, pipeline = _make_pipeline(tmp_path)
    (project / "test_a.py").write_text(
        "import module_that_does_not_exist\n\ndef test_one():\n    assert True\n"
    )
    (project / "test_b.py").write_text("def test_still_runs():\n    assert False\n")

    report_path = tmp_path / "report.xml"
    result = pipeline._run_tests(_env(), report_path)

    assert result.returncode in (1, 2)
    assert pipeline.parser.parse(report_path) == {
        "test_a": "error",
        "test_b::test_still_runs": "failed",
    }


def test_no_tests_collected_gives_clear_error(tmp_path):
    _, pipeline = _make_pipeline(tmp_path)

    with pytest.raises(RuntimeError, match="No tests were collected"):
        pipeline._run_tests(_env(), tmp_path / "report.xml")


def test_test_failure_message_includes_stdout(tmp_path, monkeypatch):
    """pytest writes diagnostics to stdout; the error must not be blank."""
    _, pipeline = _make_pipeline(tmp_path)

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 4, stdout="USAGE ERROR: bad option", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="USAGE ERROR: bad option"):
        pipeline._run_tests(_env(), tmp_path / "report.xml")


def test_test_timeout_becomes_runtime_error(tmp_path, monkeypatch):
    _, pipeline = _make_pipeline(tmp_path)

    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 1)

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="timed out"):
        pipeline._run_tests(_env(), tmp_path / "report.xml")


def test_install_failure_message_includes_output(tmp_path, monkeypatch):
    _, pipeline = _make_pipeline(tmp_path)

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 1, stdout="", stderr="No matching distribution found"
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="No matching distribution"):
        pipeline._install_project(_env(), ("requests", "1.0"))


@pytest.mark.parametrize(
    ("package", "version"),
    [
        ("--index-url=http://evil.example/simple", "1.0"),
        ("-r", "requirements.txt"),
        ("requests", "not a version"),
        ("requests[security]", "2.32.0"),
    ],
)
def test_analyze_rejects_unsafe_or_malformed_input(
    tmp_path, monkeypatch, package, version
):
    _, pipeline = _make_pipeline(tmp_path)

    def must_not_run(*args, **kwargs):
        raise AssertionError("nothing may run for invalid input")

    monkeypatch.setattr(pipeline.builder, "create", must_not_run)
    monkeypatch.setattr(subprocess, "run", must_not_run)

    with pytest.raises(ValueError):
        pipeline.analyze(package, version)


def test_stale_environments_are_cleaned_before_a_run(tmp_path):
    _, pipeline = _make_pipeline(tmp_path)

    for name in ("baseline", "candidate"):
        (pipeline.workspace / name).mkdir(parents=True)

    pipeline._clean_stale_environments()

    assert not (pipeline.workspace / "baseline").exists()
    assert not (pipeline.workspace / "candidate").exists()


def test_analyze_survives_leftover_environment_and_reports_regressions(
    tmp_path, monkeypatch
):
    """Offline end-to-end flow: stale dir present, one regression, one skip."""
    _, pipeline = _make_pipeline(tmp_path)
    (pipeline.workspace / "baseline").mkdir(parents=True)  # stale leftover

    removed = []
    monkeypatch.setattr(pipeline.builder, "create", lambda name: _env(name))
    monkeypatch.setattr(pipeline.builder, "remove", removed.append)
    monkeypatch.setattr(pipeline, "_install_project", lambda *a, **k: None)
    monkeypatch.setattr(
        pipeline,
        "_snapshot",
        lambda env: {"packaging": {"name": "packaging", "version": "1"}},
    )

    def fake_run_tests(environment, report_path):
        outcome = "failure" if environment.name == "candidate" else ""
        skipped = "<skipped/>" if environment.name == "candidate" else ""
        report_path.write_text(
            "<testsuites><testsuite>"
            f'<testcase classname="t" name="a">'
            f"{'<failure/>' if outcome else ''}</testcase>"
            f'<testcase classname="t" name="b">{skipped}</testcase>'
            '<testcase classname="t" name="c"></testcase>'
            "</testsuite></testsuites>"
        )
        return SimpleNamespace(returncode=1 if outcome else 0)

    monkeypatch.setattr(pipeline, "_run_tests", fake_run_tests)

    report = pipeline.analyze("requests", "2.32.0")

    assert report["package"] == "requests"
    assert report["candidate_version"] == "2.32.0"
    assert report["comparison"]["regressions"] == ["t::a"]
    assert report["comparison"]["newly_skipped"] == ["t::b"]
    assert len(removed) == 2  # both temporary environments cleaned up
    assert (pipeline.workspace / "dependency-analysis" / "comparison.json").is_file()


def test_override_is_installed_after_pytest(tmp_path, monkeypatch):
    """Installing pytest last could revert the upgraded package silently."""
    _, pipeline = _make_pipeline(tmp_path)
    calls = []

    monkeypatch.setattr(
        pipeline, "_pip", lambda env, args, msg: calls.append(("pip", args))
    )

    class FakeController:
        def __init__(self, python_path):
            pass

        def install_exact(self, name, version):
            calls.append(("override", name, version))
            return {"verified": True}

    monkeypatch.setattr(
        "regresscope.pipeline.DependencyUpgradeController", FakeController
    )

    result = pipeline._install_project(_env(), ("packaging", "23.0"))

    assert result == {"verified": True}
    assert [c[0] for c in calls] == ["pip", "pip", "override"]
    assert calls[1][1] == ["pytest"]  # pytest before the override
    assert calls[2] == ("override", "packaging", "23.0")


def test_baseline_has_no_override(tmp_path, monkeypatch):
    _, pipeline = _make_pipeline(tmp_path)
    monkeypatch.setattr(pipeline, "_pip", lambda *a: None)

    assert pipeline._install_project(_env()) is None


def test_version_mismatch_after_upgrade_fails_loudly(tmp_path, monkeypatch):
    _, pipeline = _make_pipeline(tmp_path)
    monkeypatch.setattr(pipeline, "_pip", lambda *a: None)

    class WrongVersion:
        def __init__(self, python_path):
            pass

        def install_exact(self, name, version):
            raise RuntimeError("Version mismatch: requested 23.0, installed 26.4")

    monkeypatch.setattr(
        "regresscope.pipeline.DependencyUpgradeController", WrongVersion
    )

    with pytest.raises(RuntimeError, match="Dependency upgrade failed.*mismatch"):
        pipeline._install_project(_env(), ("packaging", "23.0"))
