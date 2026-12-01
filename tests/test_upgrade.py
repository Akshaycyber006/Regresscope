import json
import subprocess

import pytest

from regresscope.upgrade import DependencyUpgradeController


def test_validate_package_and_version():
    name, version = DependencyUpgradeController._validate("requests", "2.32.0")

    assert name == "requests"
    assert str(version) == "2.32.0"


def test_rejects_empty_package():
    with pytest.raises(ValueError):
        DependencyUpgradeController._validate("", "2.32.0")


def test_rejects_invalid_version():
    with pytest.raises(ValueError):
        DependencyUpgradeController._validate("requests", "not-a-version")


def test_snapshot(monkeypatch):
    controller = DependencyUpgradeController("python")

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(
                [
                    {"name": "Requests", "version": "2.32.0"},
                    {"name": "pytest", "version": "8.0.0"},
                ]
            ),
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = controller.snapshot()

    assert result["requests"]["version"] == "2.32.0"
    assert result["pytest"]["version"] == "8.0.0"


def test_get_installed_version(monkeypatch):
    controller = DependencyUpgradeController("python")

    monkeypatch.setattr(
        controller,
        "snapshot",
        lambda: {
            "requests": {
                "name": "requests",
                "version": "2.32.0",
            }
        },
    )

    assert controller.get_installed_version("Requests") == "2.32.0"


def test_install_exact_verifies_version(monkeypatch):
    controller = DependencyUpgradeController("python")

    monkeypatch.setattr(controller, "_run", lambda args: "")

    monkeypatch.setattr(
        controller,
        "get_installed_version",
        lambda package: "2.32.0",
    )

    result = controller.install_exact("requests", "2.32.0")

    assert result["verified"] is True
    assert result["installed_version"] == "2.32.0"


def test_install_exact_detects_wrong_version(monkeypatch):
    controller = DependencyUpgradeController("python")

    monkeypatch.setattr(controller, "_run", lambda args: "")

    monkeypatch.setattr(
        controller,
        "get_installed_version",
        lambda package: "2.31.0",
    )

    with pytest.raises(RuntimeError, match="Version mismatch"):
        controller.install_exact("requests", "2.32.0")
