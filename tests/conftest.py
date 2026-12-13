"""Shared fixtures for PakFin tests."""

from pathlib import Path

import pytest


@pytest.fixture
def isolated_directory(tmp_path: Path) -> Path:
    """Return a temporary directory for tests that need filesystem state."""

    return tmp_path
