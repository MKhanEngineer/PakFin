import tomllib
from pathlib import Path

import pakfin
from pakfin.config import Settings


def test_package_and_settings_import() -> None:
    assert pakfin.__version__ == "0.1.0"
    assert isinstance(Settings(_env_file=None), Settings)


def test_pytest_is_configured_to_discover_tests() -> None:
    pyproject_path = Path(__file__).parents[2] / "pyproject.toml"
    project = tomllib.loads(pyproject_path.read_text())

    assert project["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]
    assert any(
        dependency.startswith("pytest")
        for dependency in project["project"]["optional-dependencies"]["dev"]
    )
