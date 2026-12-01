import os
import subprocess
import venv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class EnvironmentResult:
    name: str
    path: str
    python_path: str
    success: bool
    error: str | None = None


class EnvironmentBuilder:
    def __init__(self, workspace=".regresscope"):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def _python_path(self, environment_path):
        if os.name == "nt":
            return environment_path / "Scripts" / "python.exe"

        return environment_path / "bin" / "python"

    def create(self, name):
        environment_path = self.workspace / name

        if environment_path.exists():
            raise FileExistsError(f"Environment already exists: {environment_path}")

        try:
            venv.EnvBuilder(with_pip=True).create(environment_path)

            python_path = self._python_path(environment_path)

            return EnvironmentResult(
                name=name,
                path=str(environment_path),
                python_path=str(python_path),
                success=True,
            )

        except Exception as exc:
            return EnvironmentResult(
                name=name,
                path=str(environment_path),
                python_path="",
                success=False,
                error=str(exc),
            )

    def install(self, environment, packages):
        if not environment.success:
            raise RuntimeError("Cannot install into a failed environment")

        command = [environment.python_path, "-m", "pip", "install", *packages]

        try:
            result = subprocess.run(  # noqa: S603 - argv list, no shell
                command, capture_output=True, text=True, timeout=600, check=False
            )

            if result.returncode != 0:
                raise RuntimeError(f"Package installation failed:\n{result.stderr}")

            return result.stdout

        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Package installation timed out") from exc

    def remove(self, environment):
        import shutil

        environment_path = Path(environment.path)

        if environment_path.exists():
            shutil.rmtree(environment_path)
