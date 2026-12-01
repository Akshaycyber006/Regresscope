import pytest

from regresscope import cli


def _report(**comparison):
    base = {
        "regressions": [],
        "recovered": [],
        "collection_errors": [],
        "newly_skipped": [],
    }
    base.update(comparison)
    return {
        "package": "requests",
        "candidate_version": "2.32.0",
        "comparison": base,
    }


def _fake_pipeline(result=None, error=None):
    class FakePipeline:
        def __init__(self, project_path="."):
            pass

        def analyze(self, package, version):
            if error:
                raise error
            return result

    return FakePipeline


ARGS = ["compare", "--package", "requests", "--version", "2.32.0"]


def test_compare_exit_zero_when_clean(monkeypatch, capsys):
    monkeypatch.setattr(cli, "AnalysisPipeline", _fake_pipeline(_report()))

    assert cli.main(ARGS) == cli.EXIT_OK
    assert "Regressions: 0" in capsys.readouterr().out


def test_compare_exit_one_on_regressions(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "AnalysisPipeline",
        _fake_pipeline(_report(regressions=["t::a"])),
    )

    assert cli.main(ARGS) == cli.EXIT_REGRESSIONS
    assert "t::a" in capsys.readouterr().out


def test_compare_exit_one_on_import_failures(monkeypatch):
    monkeypatch.setattr(
        cli,
        "AnalysisPipeline",
        _fake_pipeline(_report(collection_errors=["tests.test_x"])),
    )

    assert cli.main(ARGS) == cli.EXIT_REGRESSIONS


def test_newly_skipped_alone_is_informational(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "AnalysisPipeline",
        _fake_pipeline(_report(newly_skipped=["t::b"])),
    )

    assert cli.main(ARGS) == cli.EXIT_OK
    assert "t::b" in capsys.readouterr().out


def test_compare_exit_two_when_analysis_fails(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "AnalysisPipeline",
        _fake_pipeline(error=RuntimeError("pip exploded")),
    )

    assert cli.main(ARGS) == cli.EXIT_FAILURE

    captured = capsys.readouterr()
    assert "pip exploded" in captured.err
    assert "pip exploded" not in captured.out


def test_compare_requires_package_and_version():
    with pytest.raises(SystemExit) as exc:
        cli.main(["compare", "--package", "requests"])

    assert exc.value.code == 2


def test_init_creates_workspace(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    assert cli.main(["init"]) == cli.EXIT_OK
    assert (tmp_path / ".regresscope").is_dir()


def test_analyze_prints_project_dependencies(tmp_path, monkeypatch, capsys):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0"\n'
        'requires-python = ">=3.11"\ndependencies = ["requests>=2"]\n'
    )
    monkeypatch.chdir(tmp_path)

    assert cli.main(["analyze"]) == cli.EXIT_OK

    out = capsys.readouterr().out
    assert "Project: demo" in out
    assert "requests" in out


def test_graph_outputs_json(capsys):
    import json

    assert cli.main(["graph"]) == cli.EXIT_OK

    data = json.loads(capsys.readouterr().out)
    assert {"nodes", "edges", "missing", "incompatible", "cycles"} <= set(data)


def test_python_dash_m_entry_point(tmp_path):
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "regresscope", "init"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert (tmp_path / ".regresscope").is_dir()
