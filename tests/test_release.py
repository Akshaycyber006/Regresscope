from regresscope import __version__
from regresscope.cli import main


def test_package_version_exists():
    assert isinstance(__version__, str)
    assert __version__ == "0.1.0"


def test_cli_main_is_available():
    assert callable(main)
