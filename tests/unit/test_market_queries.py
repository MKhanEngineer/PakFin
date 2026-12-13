from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from pakfin.data.csv_loader import load_historical_dataset
from pakfin.data.market_queries import PriceQueryStatus, query_historical_prices


FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.fixture

def dataset():
    return load_historical_dataset(FIXTURES / "psx_prices_valid.csv")


def test_query_filters_by_symbol_and_inclusive_date_range(dataset) -> None:
    result = query_historical_prices(
        dataset, "abc", date(2024, 1, 2), date(2024, 1, 4)
    )

    assert result.status is PriceQueryStatus.AVAILABLE
    assert [row.observation_date for row in result.observations] == [
        date(2024, 1, 2),
        date(2024, 1, 4),
    ]
    assert result.observations[-1].close == Decimal("0")
    assert result.source_period.start == date(2024, 1, 2)
    assert result.source_period.end == date(2024, 1, 4)


def test_unobserved_calendar_date_is_not_claimed_as_missing_trading_session(dataset) -> None:
    result = query_historical_prices(
        dataset, "ABC", date(2024, 1, 2), date(2024, 1, 4)
    )

    assert result.unobserved_calendar_dates == (date(2024, 1, 3),)
    assert any("do not imply" in note for note in result.notes)


def test_unknown_symbol_is_distinct_from_known_symbol_without_range_data(dataset) -> None:
    unknown = query_historical_prices(
        dataset, "NOPE", date(2024, 1, 2), date(2024, 1, 4)
    )
    known_outside = query_historical_prices(
        dataset, "ABC", date(2025, 1, 2), date(2025, 1, 4)
    )

    assert unknown.status is PriceQueryStatus.UNKNOWN_SYMBOL
    assert not unknown.observations
    assert known_outside.status is PriceQueryStatus.NO_LOCAL_DATA
    assert not known_outside.observations
    assert known_outside.source_period == dataset.source_period


def test_reversed_range_is_rejected(dataset) -> None:
    with pytest.raises(ValueError, match="start date must not be after end date"):
        query_historical_prices(
            dataset, "ABC", date(2024, 1, 4), date(2024, 1, 2)
        )


def test_invalid_date_row_is_not_attributed_to_arbitrary_query_range(tmp_path) -> None:
    path = tmp_path / "invalid-date.csv"
    path.write_text(
        "Date,Open,High,Low,Close,Volume,Symbol\n"
        "not-a-date,10,12,9,11,100,ABC\n"
        "2024-01-02,10,12,9,11,100,ABC\n"
    )
    dataset = load_historical_dataset(path)

    result = query_historical_prices(dataset, "ABC", "2024-01-02", "2024-01-02")

    assert result.issues == ()
    assert len(dataset.issues) == 1
    assert dataset.issues[0].code == "invalid_date"
