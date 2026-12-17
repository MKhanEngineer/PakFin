"""Shared fixtures for PakFin tests."""

from pathlib import Path

import pytest


@pytest.fixture
def isolated_directory(tmp_path: Path) -> Path:
    """Return a temporary directory for tests that need filesystem state."""

    return tmp_path


@pytest.fixture(autouse=True)
def isolate_long_term_memory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent any test from reading or writing the developer's real memory file."""
    monkeypatch.setenv("PAKFIN_LONG_TERM_MEMORY_PATH", str(tmp_path / "long_term_memory.json"))
