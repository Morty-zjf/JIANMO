"""Smoke tests for the installable package."""

from cross_border_agent import __version__


def test_package_import_exposes_project_version() -> None:
    assert __version__ == "0.1.0"
