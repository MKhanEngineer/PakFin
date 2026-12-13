from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from pakfin.data.csv_loader import load_historical_dataset
from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
)
from pakfin.ui.views import render_historical_search


def write_prices(path: Path) -> None:
    path.write_text(
        "Date,Open,High,Low,Close,Volume,Symbol\n"
        "2024-01-02,100.00,103.00,99.00,102.00,1200,ABC\n"
        "2024-01-04,102.00,105.00,101.00,104.00,1500,ABC\n"
        "2024-01-05,104.00,106.00,103.00,105.00,1800,ABC\n"
    )


def provider_result(**overrides: object) -> ExternalMarketResult:
    values: dict[str, object] = {
        "provider_id": "fixture-provider",
        "symbol": "ABC",
        "metric": "close",
        "value": "107.25",
        "currency_or_unit": "PKR/share",
        "observation_time": datetime(2024, 1, 8, 10, 0, tzinfo=timezone.utc),
        "retrieved_at": datetime(2024, 1, 8, 10, 2, tzinfo=timezone.utc),
        "source_uri_or_reference": "fixture:provider/ABC/close",
        "status": ExternalMarketStatus.VALIDATED,
    }
    values.update(overrides)
    return ExternalMarketResult.model_validate(values)


class FakeProvider:
    provider_id = "fixture-provider"

    def __init__(self, result: ExternalMarketResult | Exception) -> None:
        self.result = result
        self.requests: list[ExternalMarketRequest] = []

    def fetch(self, request: ExternalMarketRequest) -> ExternalMarketResult:
        self.requests.append(request)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FakeStreamlit:
    def __init__(
        self,
        *,
        symbol: str = "ABC",
        start: date,
        end: date,
        current: bool = False,
    ) -> None:
        self.symbol = symbol
        self.start = start
        self.end = end
        self.current = current
        self.dataframes: list[list[dict[str, object]]] = []
        self.headings: list[str] = []
        self.messages: list[str] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def text_input(self, label: str, *, value: str) -> str:
        return self.symbol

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


def test_e2e_local_first_search_labels_history_and_preserves_gaps(tmp_path: Path) -> None:
    csv_path = tmp_path / "prices.csv"
    write_prices(csv_path)
    dataset = load_historical_dataset(csv_path)
    provider = FakeProvider(provider_result())
    ui = FakeStreamlit(start=date(2024, 1, 2), end=date(2024, 1, 5))

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert [row.observation_date for row in outcome.historical.observations] == [
        date(2024, 1, 2),
        date(2024, 1, 4),
        date(2024, 1, 5),
    ]
    assert [row.close for row in outcome.historical.observations] == [
        Decimal("102.00"),
        Decimal("104.00"),
        Decimal("105.00"),
    ]
    assert outcome.historical.unobserved_calendar_dates == (date(2024, 1, 3),)
    assert outcome.external is None
    assert provider.requests == []
    assert ui.dataframes[0][0]["data_type"] == "Historical PSX"
    assert ui.dataframes[0][0]["source"].startswith("prices.csv:row:")
    assert any("Local source coverage: 2024-01-02 through 2024-01-05" in msg for msg in ui.messages)
    assert any("2024-01-03" in msg and "not necessarily missed" in msg for msg in ui.messages)


def test_e2e_out_of_coverage_falls_back_without_merging_provider_result(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "prices.csv"
    write_prices(csv_path)
    dataset = load_historical_dataset(csv_path)
    provider = FakeProvider(provider_result())
    ui = FakeStreamlit(start=date(2024, 1, 4), end=date(2024, 1, 9))

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert len(provider.requests) == 1
    assert provider.requests[0].symbol == "ABC"
    assert provider.requests[0].period == outcome.historical.requested_period
    assert [row.observation_date for row in outcome.historical.observations] == [
        date(2024, 1, 4),
        date(2024, 1, 5),
    ]
    assert outcome.external is provider.result
    assert len(ui.dataframes) == 2
    assert all(row["data_type"] == "Historical PSX" for row in ui.dataframes[0])
    provider_row = ui.dataframes[1][0]
    assert provider_row["data_type"] == "Provider-supplied"
    assert provider_row["provider"] == "fixture-provider"
    assert provider_row["source"] == "fixture:provider/ABC/close"
    assert provider_row["value"] == Decimal("107.25")
    assert provider_row["observation_time"] == provider.result.observation_time.isoformat()
    assert provider_row["retrieved_at"] == provider.result.retrieved_at.isoformat()
    assert "External provider data" in ui.headings[-1]


def test_e2e_current_provider_values_are_labeled_live_separately(tmp_path: Path) -> None:
    csv_path = tmp_path / "prices.csv"
    write_prices(csv_path)
    dataset = load_historical_dataset(csv_path)
    provider = FakeProvider(provider_result())
    ui = FakeStreamlit(
        start=date(2024, 1, 2), end=date(2024, 1, 5), current=True
    )

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert provider.requests[0].period == "current"
    assert len(ui.dataframes) == 2
    assert ui.dataframes[0][0]["data_type"] == "Historical PSX"
    assert ui.dataframes[1][0]["data_type"] == "Provider-supplied current/live"
    assert "Current provider data" in ui.headings[-1]
    assert outcome.historical.observations[0].observation_date == date(2024, 1, 2)
    assert ui.dataframes[1][0]["observation_time"] != ui.dataframes[0][0]["observation_date"]


def test_e2e_missing_local_range_and_unavailable_provider_are_explained(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "prices.csv"
    write_prices(csv_path)
    dataset = load_historical_dataset(csv_path)
    ui = FakeStreamlit(start=date(2024, 1, 8), end=date(2024, 1, 9))

    outcome = render_historical_search(ui, dataset, provider=None)

    assert outcome is not None
    assert outcome.historical.observations == ()
    assert isinstance(outcome.external, ExternalDataUnavailable)
    assert ui.dataframes == []
    assert any("No local historical observations" in msg for msg in ui.messages)
    assert any("not configured" in msg for msg in ui.messages)
    assert any("Latest local data date: 2024-01-05" in msg for msg in ui.messages)


def test_e2e_provider_failure_keeps_available_local_observations(tmp_path: Path) -> None:
    csv_path = tmp_path / "prices.csv"
    write_prices(csv_path)
    dataset = load_historical_dataset(csv_path)
    provider = FakeProvider(RuntimeError("provider unavailable"))
    ui = FakeStreamlit(start=date(2024, 1, 4), end=date(2024, 1, 9))

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert len(provider.requests) == 1
    assert len(outcome.historical.observations) == 2
    assert isinstance(outcome.external, ExternalDataUnavailable)
    assert ui.dataframes[0][0]["data_type"] == "Historical PSX"
    assert any("External provider request failed" in msg for msg in ui.messages)
