from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from pakfin.schemas import Company, DateRange, HistoricalMarketObservation


def observation(**overrides: object) -> HistoricalMarketObservation:
    values: dict[str, object] = {
        "symbol": " abc ",
        "observation_date": "2024-01-02",
        "open": "10.2500",
        "high": "12.00",
        "low": "9.50",
        "close": "11.75",
        "volume": "100",
        "source_id": "prices.csv:row:2:ABC:2024-01-02",
        "retrieved_at": None,
        "source_period": {"start": "2024-01-02", "end": "2024-01-04"},
    }
    values.update(overrides)
    return HistoricalMarketObservation.model_validate(values)


def test_company_normalizes_symbol_and_allows_unknown_name_and_exchange() -> None:
    company = Company(symbol=" abc ", name=None, exchange=None)

    assert company.symbol == "ABC"
    assert company.name is None
    assert company.exchange is None


@pytest.mark.parametrize("symbol", ["", "   ", None])
def test_company_rejects_empty_or_missing_symbol(symbol: object) -> None:
    with pytest.raises(ValidationError):
        Company(symbol=symbol)


def test_observation_preserves_decimal_precision_and_explicit_zero() -> None:
    row = observation(open="10.2500", close="0", low="0", high="12", volume="0")

    assert row.symbol == "ABC"
    assert row.observation_date == date(2024, 1, 2)
    assert row.open == Decimal("10.2500")
    assert row.close == Decimal("0")
    assert row.volume == 0
    assert row.retrieved_at is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("open", ""),
        ("high", "NaN"),
        ("low", "-1"),
        ("close", None),
        ("volume", "1.5"),
        ("source_id", ""),
    ],
)
def test_observation_rejects_invalid_or_missing_fields(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        observation(**{field: value})


def test_observation_requires_retrieved_at_field_but_accepts_unknown_value() -> None:
    values = observation().model_dump()
    values.pop("retrieved_at")

    with pytest.raises(ValidationError):
        HistoricalMarketObservation.model_validate(values)


def test_observation_rejects_inconsistent_ohlc_range() -> None:
    with pytest.raises(ValidationError):
        observation(high="10")


def test_date_range_requires_start_not_after_end() -> None:
    with pytest.raises(ValidationError):
        DateRange(start="2024-01-05", end="2024-01-04")
