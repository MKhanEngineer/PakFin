from pathlib import Path

import pytest

from pakfin.data.csv_loader import DatasetReadError, load_historical_dataset


FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_loader_excludes_bad_rows_and_reports_each_problem() -> None:
    dataset = load_historical_dataset(FIXTURES / "psx_prices_invalid_rows.csv")

    assert len(dataset.observations) == 1
    assert {issue.code for issue in dataset.issues} == {
        "invalid_date",
        "invalid_value",
        "inconsistent_ohlc",
    }
    assert dataset.source_period is not None


def test_loader_rejects_missing_required_columns(tmp_path: Path) -> None:
    path = tmp_path / "missing.csv"
    path.write_text("Date,Symbol\n2024-01-02,ABC\n")

    with pytest.raises(DatasetReadError, match="missing required columns"):
        load_historical_dataset(path)


def test_loader_reports_identical_and_conflicting_duplicates(tmp_path: Path) -> None:
    path = tmp_path / "duplicates.csv"
    path.write_text(
        "Date,Open,High,Low,Close,Volume,Symbol\n"
        "2024-01-02,10,12,9,11,100,ABC\n"
        "2024-01-02,10,12,9,11,100,ABC\n"
        "2024-01-03,10,12,9,11,100,ABC\n"
        "2024-01-03,10,13,9,12,100,ABC\n"
    )

    dataset = load_historical_dataset(path)

    assert [row.observation_date.isoformat() for row in dataset.observations] == [
        "2024-01-02"
    ]
    assert {issue.code for issue in dataset.issues} == {
        "duplicate_identical_row",
        "conflicting_duplicate",
    }


def test_loader_does_not_modify_input_file(tmp_path: Path) -> None:
    path = FIXTURES / "psx_prices_valid.csv"
    before = path.read_bytes()
    load_historical_dataset(path)
    assert path.read_bytes() == before
