import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


def _as_text(value):
    """TimeoutExpired may carry bytes even when text mode was requested."""
    if value is None:
        return ""

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return value


@dataclass
class TestRunResult:
    __test__ = False  # not a pytest test class

    environment: str
    command: list
    return_code: int | None
    success: bool
    duration: float
    stdout: str
    stderr: str
    error: str | None = None


class TestRunner:
    __test__ = False  # not a pytest test class

    def __init__(self, timeout=300):
        self.timeout = timeout

    def run(self, environment, project_path=".", test_path=None):
        project_path = Path(project_path).resolve()

        if not project_path.is_dir():
            raise NotADirectoryError(project_path)

        if not environment.success:
            raise RuntimeError("Environment is not available")

        command = [environment.python_path, "-m", "pytest", "-q"]

        if test_path:
            command.append(str(test_path))

        process_env = os.environ.copy()
        process_env["PYTHONNOUSERSITE"] = "1"

        start = time.monotonic()

        try:
            result = subprocess.run(  # noqa: S603
                command,
                cwd=project_path,
                env=process_env,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )

            duration = time.monotonic() - start

            return TestRunResult(
                environment=environment.name,
                command=command,
                return_code=result.returncode,
                success=result.returncode == 0,
                duration=round(duration, 3),
                stdout=result.stdout,
                stderr=result.stderr,
            )

        except subprocess.TimeoutExpired as exc:
            duration = time.monotonic() - start

            return TestRunResult(
                environment=environment.name,
                command=command,
                return_code=None,
                success=False,
                duration=round(duration, 3),
                stdout=_as_text(exc.stdout),
                stderr=_as_text(exc.stderr),
                error=f"Test execution exceeded {self.timeout} seconds",
            )

        except OSError as exc:
            duration = time.monotonic() - start

            return TestRunResult(
                environment=environment.name,
                command=command,
                return_code=None,
                success=False,
                duration=round(duration, 3),
                stdout="",
                stderr="",
                error=str(exc),
            )
