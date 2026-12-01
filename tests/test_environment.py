import pytest

from regresscope.environment import EnvironmentBuilder


def test_create_environment(tmp_path):
    builder = EnvironmentBuilder(tmp_path)

    result = builder.create("baseline")

    assert result.success is True
    assert result.name == "baseline"
    assert result.python_path

    builder.remove(result)


def test_prevent_duplicate_environment(tmp_path):
    builder = EnvironmentBuilder(tmp_path)

    builder.create("baseline")

    with pytest.raises(FileExistsError):
        builder.create("baseline")


def test_remove_environment(tmp_path):
    builder = EnvironmentBuilder(tmp_path)

    result = builder.create("candidate")

    builder.remove(result)

    assert not (tmp_path / "candidate").exists()


def test_environment_python_runs(tmp_path):
    import subprocess

    builder = EnvironmentBuilder(tmp_path)
    result = builder.create("baseline")

    output = subprocess.run(
        [result.python_path, "--version"], capture_output=True, text=True, check=True
    )

    assert "Python" in output.stdout
