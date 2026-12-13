from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from pakfin.data.csv_loader import load_historical_dataset
from pakfin.data.market_queries import PriceQueryStatus
from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
)
from pakfin.ui.views import render_historical_search, search_historical_prices


def make_dataset(tmp_path: Path):
    csv_path = tmp_path / "prices.csv"
    csv_path.write_text(
        "Date,Open,High,Low,Close,Volume,Symbol\n"
        "2024-01-02,100,103,99,102,1200,ABC\n"
        "2024-01-03,102,105,101,104,1500,ABC\n"
        "2024-01-05,104,106,103,105,1800,ABC\n"
    )
    return load_historical_dataset(csv_path)


def provider_result(**overrides: object) -> ExternalMarketResult:
    values: dict[str, object] = {
        "provider_id": "fake-market",
        "symbol": "ABC",
        "metric": "close",
        "value": "107.25",
        "currency_or_unit": "PKR/share",
        "observation_time": datetime(2024, 1, 7, 9, 0, tzinfo=timezone.utc),
        "retrieved_at": datetime(2024, 1, 7, 9, 2, tzinfo=timezone.utc),
        "source_uri_or_reference": "fixture:fake-market:ABC",
        "status": ExternalMarketStatus.VALIDATED,
    }
    values.update(overrides)
    return ExternalMarketResult.model_validate(values)


class FakeProvider:
    provider_id = "fake-market"

    def __init__(self, response: ExternalMarketResult) -> None:
        self.response = response
        self.requests: list[ExternalMarketRequest] = []

    def fetch(self, request: ExternalMarketRequest) -> ExternalMarketResult:
        self.requests.append(request)
        return self.response


class FakeStreamlit:
    def __init__(self, *, start: date, end: date, current: bool = False) -> None:
        self.start = start
        self.end = end
        self.current = current
        self.dataframes: list[list[dict[str, object]]] = []
        self.messages: list[str] = []
        self.headings: list[str] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def text_input(self, label: str, *, value: str) -> str:
        return "ABC"

    def date_input(self, label: str, *, value: date) -> date:
        return self.start if label == "Start date" else self.end

    def checkbox(self, label: str, *, value: bool) -> bool:
        return self.current

    def button(self, label: str) -> bool:
        return True

    def dataframe(self, value: list[dict[str, object]], **kwargs: object) -> None:
        self.dataframes.append(value)

    def caption(self, value: str) -> None:
        self.messages.append(value)

    def warning(self, value: str) -> None:
        self.messages.append(value)

    def info(self, value: str) -> None:
        self.messages.append(value)

    def error(self, value: str) -> None:
        self.messages.append(value)


def test_local_history_is_first_and_calendar_gaps_remain_visible(tmp_path: Path) -> None:
    dataset = make_dataset(tmp_path)
    provider = FakeProvider(provider_result())

    outcome = search_historical_prices(
        dataset, "ABC", date(2024, 1, 2), date(2024, 1, 5), provider=provider
    )

    assert outcome.historical.status is PriceQueryStatus.AVAILABLE
    assert [row.close for row in outcome.historical.observations] == [
        Decimal("102"),
        Decimal("104"),
        Decimal("105"),
    ]
    assert outcome.historical.unobserved_calendar_dates == (date(2024, 1, 4),)
    assert outcome.historical.observations[0].source_id.startswith("prices.csv:row:")
    assert outcome.external is None
    assert provider.requests == []


def test_out_of_coverage_request_uses_provider_without_merging_results(
    tmp_path: Path,
) -> None:
    dataset = make_dataset(tmp_path)
    provider = FakeProvider(provider_result())

    outcome = search_historical_prices(
        dataset, "ABC", date(2024, 1, 3), date(2024, 1, 7), provider=provider
    )

    assert [row.observation_date for row in outcome.historical.observations] == [
        date(2024, 1, 3),
        date(2024, 1, 5),
    ]
    assert outcome.historical.unobserved_calendar_dates == (date(2024, 1, 4),)
    assert len(provider.requests) == 1
    assert provider.requests[0].period == outcome.historical.requested_period
    assert outcome.external is provider.response
    assert outcome.external.provider_id == "fake-market"
    assert outcome.external.source_uri_or_reference == "fixture:fake-market:ABC"
    assert outcome.external.observation_time == provider.response.observation_time
    assert outcome.external.retrieved_at == provider.response.retrieved_at


def test_current_request_calls_provider_even_when_local_history_exists(
    tmp_path: Path,
) -> None:
    dataset = make_dataset(tmp_path)
    provider = FakeProvider(provider_result())

    outcome = search_historical_prices(
        dataset,
        "ABC",
        date(2024, 1, 2),
        date(2024, 1, 5),
        provider=provider,
        include_current_data=True,
    )

    assert len(outcome.historical.observations) == 3
    assert provider.requests[0].period == "current"
    assert outcome.current_requested is True
    assert outcome.external is provider.response


def test_ui_labels_historical_and_provider_values_separately(tmp_path: Path) -> None:
    dataset = make_dataset(tmp_path)
    provider = FakeProvider(provider_result())
    ui = FakeStreamlit(start=date(2024, 1, 3), end=date(2024, 1, 7))

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert ui.headings == [
        "Historical PSX price search",
        "Historical PSX observations",
        "External provider data (separate from historical PSX)",
    ]
    assert ui.dataframes[0][0]["data_type"] == "Historical PSX"
    assert ui.dataframes[0][0]["source"].startswith("prices.csv:row:")
    assert ui.dataframes[1][0]["data_type"] == "Provider-supplied"
    assert ui.dataframes[1][0]["provider"] == "fake-market"
    assert ui.dataframes[1][0]["source"] == "fixture:fake-market:ABC"
    assert ui.dataframes[1][0]["observation_time"] == provider.response.observation_time.isoformat()
    assert ui.dataframes[1][0]["retrieved_at"] == provider.response.retrieved_at.isoformat()
    assert any("not necessarily missed PSX trading sessions" in message for message in ui.messages)


def test_ui_labels_current_provider_result_separately(tmp_path: Path) -> None:
    dataset = make_dataset(tmp_path)
    provider = FakeProvider(provider_result())
    ui = FakeStreamlit(start=date(2024, 1, 2), end=date(2024, 1, 5), current=True)

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert outcome.current_requested is True
    assert provider.requests[0].period == "current"
    assert ui.headings[-1] == "Current provider data"
    assert ui.dataframes[0][0]["data_type"] == "Historical PSX"
    assert ui.dataframes[1][0]["data_type"] == "Provider-supplied current/live"


def test_unavailable_provider_keeps_local_rows_and_reports_latest_local_date(
    tmp_path: Path,
) -> None:
    dataset = make_dataset(tmp_path)
    ui = FakeStreamlit(start=date(2024, 1, 3), end=date(2024, 1, 7))

    outcome = render_historical_search(ui, dataset, provider=None)

    assert outcome is not None
    assert isinstance(outcome.external, ExternalDataUnavailable)
    assert [row.observation_date for row in outcome.historical.observations] == [
        date(2024, 1, 3),
        date(2024, 1, 5),
    ]
    assert ui.dataframes[0][0]["data_type"] == "Historical PSX"
    assert any("provider is not configured" in message for message in ui.messages)
    assert any("Latest local data date: 2024-01-05" in message for message in ui.messages)


@pytest.mark.parametrize(
    "status",
    [ExternalMarketStatus.STALE, ExternalMarketStatus.INVALID, ExternalMarketStatus.UNAVAILABLE],
)
def test_nonvalidated_provider_values_are_not_rendered_and_unavailable_includes_local_date(
    tmp_path: Path, status: ExternalMarketStatus
) -> None:
    dataset = make_dataset(tmp_path)
    provider = FakeProvider(provider_result(status=status))
    ui = FakeStreamlit(start=date(2024, 1, 3), end=date(2024, 1, 7))

    render_historical_search(ui, dataset, provider=provider)

    assert len(ui.dataframes) == 1
    assert any(f"status: {status.value}; value not used" in message for message in ui.messages)
    if status is ExternalMarketStatus.UNAVAILABLE:
        assert any("Latest local data date: 2024-01-05" in message for message in ui.messages)
