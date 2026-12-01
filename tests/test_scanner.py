from regresscope.scanner import ProjectScanner


def test_scan_pyproject(tmp_path):

    content = """
[project]
name = "demo-project"
requires-python = ">=3.11"
dependencies = [
    "requests>=2.31",
    "numpy<3"
]
"""

    (tmp_path / "pyproject.toml").write_text(content)

    scanner = ProjectScanner(tmp_path)
    result = scanner.scan()

    assert result["project_name"] == "demo-project"
    assert result["python_requirement"] == ">=3.11"
    assert len(result["dependencies"]) == 2
    assert result["dependencies"][0]["name"] == "requests"


def test_scan_requirements(tmp_path):

    content = """
requests>=2.31
numpy<3
# this is a comment
"""

    (tmp_path / "requirements.txt").write_text(content)

    scanner = ProjectScanner(tmp_path)
    result = scanner.scan()

    assert len(result["dependencies"]) == 2
    assert result["dependencies"][1]["name"] == "numpy"


def test_empty_project(tmp_path):

    scanner = ProjectScanner(tmp_path)
    result = scanner.scan()

    assert result["dependencies"] == []
