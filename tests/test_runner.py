import sys
from types import SimpleNamespace

import pytest

import regresscope.runner as runner_module


def _env(success=True):
    return SimpleNamespace(name="baseline", python_path=sys.executable, success=success)


@pytest.fixture
def passing_project(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    return tmp_path


def test_run_passing_suite(passing_project):
    result = runner_module.TestRunner().run(_env(), passing_project)

    assert result.success is True
    assert result.return_code == 0
    assert result.environment == "baseline"
    assert result.error is None


def test_run_failing_suite(tmp_path):
    (tmp_path / "test_bad.py").write_text("def test_bad():\n    assert False\n")

    result = runner_module.TestRunner().run(_env(), tmp_path)

    assert result.success is False
    assert result.return_code == 1
    assert "test_bad" in result.stdout


def test_run_single_test_path(tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    (tmp_path / "test_bad.py").write_text("def test_bad():\n    assert False\n")

    result = runner_module.TestRunner().run(_env(), tmp_path, test_path="test_ok.py")

    assert result.success is True


def test_timeout_is_reported_with_text_output(tmp_path):
    (tmp_path / "test_slow.py").write_text(
        "import time\n\ndef test_slow():\n    time.sleep(10)\n"
    )

    result = runner_module.TestRunner(timeout=1).run(_env(), tmp_path)

    assert result.success is False
    assert result.return_code is None
    assert "exceeded 1 seconds" in result.error
    assert isinstance(result.stdout, str)
    assert isinstance(result.stderr, str)


def test_missing_interpreter_is_reported(passing_project):
    env = SimpleNamespace(name="broken", python_path="/no/such/python", success=True)

    result = runner_module.TestRunner().run(env, passing_project)

    assert result.success is False
    assert result.error


def test_rejects_failed_environment(passing_project):
    with pytest.raises(RuntimeError):
        runner_module.TestRunner().run(_env(success=False), passing_project)


def test_rejects_missing_project(tmp_path):
    with pytest.raises(NotADirectoryError):
        runner_module.TestRunner().run(_env(), tmp_path / "missing")


def test_as_text_handles_bytes_none_and_str():
    assert runner_module._as_text(None) == ""
    assert runner_module._as_text(b"caf\xc3\xa9") == "café"
    assert runner_module._as_text(b"\xff") == "\ufffd"
    assert runner_module._as_text("plain") == "plain"
