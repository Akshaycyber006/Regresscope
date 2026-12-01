"""End-to-end baseline vs candidate dependency upgrade analysis."""

import json
import shutil
import subprocess
from pathlib import Path

from regresscope.comparator import ResultComparator
from regresscope.environment import EnvironmentBuilder
from regresscope.evidence import JUnitParser
from regresscope.runner import TestRunner
from regresscope.upgrade import DependencyUpgradeController

# pytest exit codes that still produce a usable JUnit report:
#   0 = all passed, 1 = some tests failed,
#   2 = interrupted or collection errors (a module could not be imported).
ACCEPTED_PYTEST_EXIT_CODES = (0, 1, 2)
NO_TESTS_COLLECTED = 5

OUTPUT_TAIL_CHARS = 2000


def _tail(text):
    text = text or ""

    if len(text) <= OUTPUT_TAIL_CHARS:
        return text

    return "...\n" + text[-OUTPUT_TAIL_CHARS:]


def _format_output(result):
    """Combine stdout and stderr: pytest reports problems on stdout."""
    parts = [_tail(result.stdout), _tail(result.stderr)]
    return "\n".join(part for part in parts if part.strip())


class AnalysisPipeline:
    def __init__(self, project_path=".", workspace=".regresscope"):
        self.project_path = Path(project_path).resolve()
        self.workspace = Path(workspace).resolve()

        self.builder = EnvironmentBuilder(self.workspace)
        self.runner = TestRunner(timeout=300)
        self.parser = JUnitParser()
        self.comparator = ResultComparator()

    def _pip(self, environment, arguments, failure_message):
        command = [
            environment.python_path,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            *arguments,
        ]

        try:
            result = subprocess.run(  # noqa: S603
                command,
                capture_output=True,
                text=True,
                timeout=600,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"{failure_message}: timed out after 600s") from exc

        if result.returncode != 0:
            raise RuntimeError(f"{failure_message}:\n{_format_output(result)}")

    def _install_project(self, environment, override=None):
        """Install the project, its test tooling, then the upgrade last.

        Order matters: pytest (and anything else installed later) can pull a
        shared dependency back to a newer version and silently undo the
        upgrade, so the override is applied last and its version is verified.

        ``override`` is an optional ``(package_name, version)`` tuple. Returns
        the verification record for the override, or None.
        """
        self._pip(
            environment,
            ["-e", str(self.project_path)],
            "Project installation failed",
        )

        self._pip(environment, ["pytest"], "Pytest installation failed")

        if override is None:
            return None

        package_name, version = override

        try:
            return DependencyUpgradeController(environment.python_path).install_exact(
                package_name, str(version)
            )
        except RuntimeError as exc:
            raise RuntimeError(f"Dependency upgrade failed: {exc}") from exc

    def _snapshot(self, environment):
        return DependencyUpgradeController(environment.python_path).snapshot()

    def _run_tests(self, environment, report_path):
        command = [
            environment.python_path,
            "-m",
            "pytest",
            "-q",
            # Without this, one import error aborts the whole session and every
            # other test is silently reported as "removed" instead of run.
            "--continue-on-collection-errors",
            f"--junitxml={report_path}",
        ]

        try:
            result = subprocess.run(  # noqa: S603
                command,
                cwd=self.project_path,
                capture_output=True,
                text=True,
                timeout=self.runner.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"Test execution in '{environment.name}' timed out "
                f"after {self.runner.timeout}s"
            ) from exc

        if result.returncode == NO_TESTS_COLLECTED:
            raise RuntimeError(
                f"No tests were collected in '{environment.name}'. "
                "Regresscope needs a pytest test suite to compare."
            )

        if (
            result.returncode not in ACCEPTED_PYTEST_EXIT_CODES
            or not Path(report_path).is_file()
        ):
            raise RuntimeError(
                f"Test execution failed in '{environment.name}' "
                f"(pytest exit code {result.returncode}):\n"
                f"{_format_output(result)}"
            )

        return result

    def _clean_stale_environments(self):
        """Remove environments left behind by an interrupted earlier run."""
        for name in ("baseline", "candidate"):
            shutil.rmtree(self.workspace / name, ignore_errors=True)

    def analyze(self, package, version):
        if not self.project_path.is_dir():
            raise NotADirectoryError(self.project_path)

        if not package or not version:
            raise ValueError("Package and version are required")

        # Reject option-like or malformed input before anything reaches pip.
        package_name, parsed_version = DependencyUpgradeController._validate(
            package, version
        )

        safe_name = "dependency-analysis"
        analysis_dir = self.workspace / safe_name

        if analysis_dir.exists():
            shutil.rmtree(analysis_dir)

        analysis_dir.mkdir(parents=True)
        self._clean_stale_environments()

        baseline = None
        candidate = None

        try:
            # Create separate environments.
            baseline = self.builder.create("baseline")
            candidate = self.builder.create("candidate")

            if not baseline.success or not candidate.success:
                errors = [e.error for e in (baseline, candidate) if e.error]
                raise RuntimeError(
                    "Could not create both environments: " + "; ".join(errors)
                )

            # Install project dependencies into each environment.
            self._install_project(baseline)
            upgrade = self._install_project(candidate, (package_name, parsed_version))

            baseline_packages = self._snapshot(baseline)
            candidate_packages = self._snapshot(candidate)

            baseline_report = analysis_dir / "baseline.xml"
            candidate_report = analysis_dir / "candidate.xml"

            # Run the same test suite in both environments.
            baseline_run = self._run_tests(baseline, baseline_report)
            candidate_run = self._run_tests(candidate, candidate_report)

            # Extract individual test outcomes.
            baseline_results = self.parser.parse(baseline_report)
            candidate_results = self.parser.parse(candidate_report)

            # Compare test outcomes.
            comparison = self.comparator.compare(
                baseline_results,
                candidate_results,
            )

            report = {
                "project": str(self.project_path),
                "package": package_name,
                "candidate_version": str(parsed_version),
                "upgrade": upgrade,
                "baseline": {
                    "return_code": baseline_run.returncode,
                    "tests": baseline_results,
                    "packages": baseline_packages,
                },
                "candidate": {
                    "return_code": candidate_run.returncode,
                    "tests": candidate_results,
                    "packages": candidate_packages,
                },
                "comparison": comparison.to_dict(),
            }

            report_path = analysis_dir / "comparison.json"

            report_path.write_text(
                json.dumps(report, indent=4),
                encoding="utf-8",
            )

            return report

        finally:
            # Remove temporary environments after analysis.
            if baseline is not None:
                self.builder.remove(baseline)

            if candidate is not None:
                self.builder.remove(candidate)
