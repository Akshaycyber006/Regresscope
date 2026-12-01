"""Install and verify an exact dependency version in an environment."""

import json
import subprocess
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version


class DependencyUpgradeController:
    def __init__(self, python_path, timeout=600):
        self.python_path = str(python_path)
        self.timeout = timeout

    def _run(self, arguments):
        command = [
            self.python_path,
            "-m",
            "pip",
            *arguments,
        ]

        try:
            result = subprocess.run(  # noqa: S603 - argv list, no shell
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Dependency operation timed out") from exc
        except OSError as exc:
            raise RuntimeError(f"Could not execute pip: {exc}") from exc

        if result.returncode != 0:
            raise RuntimeError(f"Dependency operation failed:\n{result.stderr}")

        return result.stdout

    @staticmethod
    def _validate(package, version):
        if not isinstance(package, str) or not package.strip():
            raise ValueError("Package name is required")

        if not isinstance(version, str) or not version.strip():
            raise ValueError("Package version is required")

        try:
            requirement = Requirement(f"{package}=={version}")
            parsed_version = Version(version)
        except Exception as exc:
            raise ValueError(
                f"Invalid package or version: {package}=={version}"
            ) from exc

        if (
            requirement.url is not None
            or requirement.extras
            or str(requirement.specifier) != f"=={version}"
        ):
            raise ValueError("Provide a package name and exact version only")

        return requirement.name, parsed_version

    def install_exact(self, package, version):
        package_name, parsed_version = self._validate(package, version)

        self._run(
            [
                "install",
                "--disable-pip-version-check",
                "--upgrade",
                f"{package_name}=={parsed_version}",
            ]
        )

        installed = self.get_installed_version(package_name)

        if installed is None:
            raise RuntimeError(f"{package_name} was not found after installation")

        if Version(installed) != parsed_version:
            raise RuntimeError(
                f"Version mismatch: requested {parsed_version}, installed {installed}"
            )

        return {
            "package": package_name,
            "requested_version": str(parsed_version),
            "installed_version": installed,
            "verified": True,
        }

    def snapshot(self):
        output = self._run(["list", "--format=json"])

        try:
            packages = json.loads(output)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Could not read pip package list") from exc

        snapshot = {}

        for package in packages:
            name = package.get("name")
            version = package.get("version")

            if name and version:
                snapshot[canonicalize_name(name)] = {
                    "name": name,
                    "version": version,
                }

        return dict(sorted(snapshot.items()))

    def get_installed_version(self, package):
        key = canonicalize_name(package)
        return self.snapshot().get(key, {}).get("version")

    def save_snapshot(self, destination):
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

        data = self.snapshot()

        destination.write_text(
            json.dumps(data, indent=4),
            encoding="utf-8",
        )

        return destination
