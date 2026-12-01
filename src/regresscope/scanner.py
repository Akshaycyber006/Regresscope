import tomllib
from pathlib import Path

from packaging.requirements import Requirement


class ProjectScanner:
    def __init__(self, project_path="."):
        self.project_path = Path(project_path).resolve()

    def scan(self):
        if not self.project_path.exists():
            raise FileNotFoundError(self.project_path)

        if not self.project_path.is_dir():
            raise NotADirectoryError(self.project_path)

        result = {
            "project_path": str(self.project_path),
            "project_name": self.project_path.name,
            "python_requirement": None,
            "dependencies": [],
            "files_found": [],
        }

        self._scan_pyproject(result)
        self._scan_requirements(result)

        return result

    def _scan_pyproject(self, result):
        file = self.project_path / "pyproject.toml"

        if not file.is_file():
            return

        with file.open("rb") as f:
            data = tomllib.load(f)

        project = data.get("project", {})

        result["project_name"] = project.get("name", result["project_name"])

        result["python_requirement"] = project.get("requires-python")

        for item in project.get("dependencies", []):
            result["dependencies"].append(
                self._parse_requirement(item, "pyproject.toml")
            )

        result["files_found"].append("pyproject.toml")

    def _scan_requirements(self, result):
        file = self.project_path / "requirements.txt"

        if not file.is_file():
            return

        result["files_found"].append("requirements.txt")

        for line in file.read_text(encoding="utf-8").splitlines():
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith(("-r ", "--requirement ")):
                continue

            if line.startswith(("-e ", "--editable ")):
                continue

            if line.startswith(("-f ", "--find-links ")):
                continue

            if line.startswith("--"):
                continue

            result["dependencies"].append(
                self._parse_requirement(line, "requirements.txt")
            )

    @staticmethod
    def _parse_requirement(value, source):
        try:
            requirement = Requirement(value)

            return {
                "name": requirement.name,
                "specifier": str(requirement.specifier),
                "source": source,
                "valid": True,
            }

        except Exception:
            return {"raw": value, "source": source, "valid": False}
