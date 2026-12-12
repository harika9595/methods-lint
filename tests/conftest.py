from pathlib import Path

import pytest

from methods_lint import data

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def sample_index() -> dict:
    return data.build_index(FIXTURES / "cellosaurus_sample.txt")


@pytest.fixture()
def data_home(tmp_path, monkeypatch, sample_index):
    """A temporary data directory that already holds the sample index."""
    monkeypatch.setenv("METHODS_LINT_DATA", str(tmp_path / "data"))
    data.write_index(sample_index)
    return tmp_path / "data"
