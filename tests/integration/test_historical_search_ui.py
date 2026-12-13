from datetime import date, datetime, timezone
from pathlib import Path

from pakfin.data.csv_loader import HistoricalDataset, load_historical_dataset
from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
)
from pakfin.ui.views import render_historical_search


FIXTURES = Path(__file__).parents[1] / "fixtures"


class FakeStreamlit:
    """Capture the view's input and rendering calls without a Streamlit install."""

    def __init__(
        self,
        *,
        symbol: str,
        start: date,
        end: date,
        current: bool = False,
    ) -> None:
        self.selected_symbol = symbol
        self.selected_start = start
        self.selected_end = end
        self.current = current
        self.inputs: dict[str, object] = {}
        self.headings: list[str] = []
        self.tables: list[list[dict[str, object]]] = []
        self.captions: list[str] = []
        self.warnings: list[str] = []
        self.infos: list[str] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def text_input(self, label: str, *, value: str) -> str:
        self.inputs[label] = value
        return self.selected_symbol

    def date_input(self, label: str, *, value: date) -> date:
        self.inputs[label] = value
        return self.selected_start if label == "Start date" else self.selected_end

    def checkbox(self, label: str, *, value: bool) -> bool:
        self.inputs[label] = value
        return self.current

    def button(self, label: str) -> bool:
        self.inputs[label] = True
        return True

    def dataframe(self, value: list[dict[str, object]], **kwargs: object) -> None:
        self.tables.append(value)

    def caption(self, value: str) -> None:
        self.captions.append(value)

    def warning(self, value: str) -> None:
        self.warnings.append(value)

    def info(self, value: str) -> None:
        self.infos.append(value)

    def error(self, value: str) -> None:
        self.warnings.append(value)


class FakeProvider:
    provider_id = "fixture-provider"

    def __init__(self) -> None:
        self.requests: list[ExternalMarketRequest] = []

    def fetch(self, request: ExternalMarketRequest) -> ExternalMarketResult:
        self.requests.append(request)
        return ExternalMarketResult(
            provider_id=self.provider_id,
            symbol=request.symbol,
            metric="close",
            value="23.50",
            currency_or_unit="PKR/share",
            observation_time=datetime(2024, 1, 5, 11, 0, tzinfo=timezone.utc),
            retrieved_at=datetime(2024, 1, 5, 11, 2, tzinfo=timezone.utc),
            source_uri_or_reference="fixture:provider/XYZ/close",
            status=ExternalMarketStatus.VALIDATED,
        )


def load_fixture_dataset() -> HistoricalDataset:
    return load_historical_dataset(FIXTURES / "psx_prices_valid.csv")


def test_symbol_and_date_inputs_drive_historical_table_and_coverage() -> None:
    dataset = load_fixture_dataset()
    ui = FakeStreamlit(
        symbol="XYZ", start=date(2024, 1, 2), end=date(2024, 1, 4)
    )

    outcome = render_historical_search(ui, dataset)

    assert outcome is not None
    assert outcome.historical.symbol == "XYZ"
    assert outcome.historical.requested_period.start == date(2024, 1, 2)
    assert outcome.historical.requested_period.end == date(2024, 1, 4)
    assert [row["symbol"] for row in ui.tables[0]] == ["XYZ"]
    assert ui.tables[0][0]["observation_date"] == "2024-01-03"
    assert ui.tables[0][0]["close"] == 22
    assert ui.tables[0][0]["data_type"] == "Historical PSX"
    assert ui.tables[0][0]["source"].startswith("psx_prices_valid.csv:row:")
    assert any("Local source coverage: 2024-01-02 through 2024-01-04" in line for line in ui.captions)
    assert any("2024-01-02, 2024-01-04" in line for line in ui.warnings)
    assert any("not necessarily missed PSX trading sessions" in line for line in ui.warnings)
    assert outcome.external is None


def test_current_provider_results_render_separately_with_source_timestamps() -> None:
    dataset = load_fixture_dataset()
    provider = FakeProvider()
    ui = FakeStreamlit(
        symbol="XYZ",
        start=date(2024, 1, 2),
        end=date(2024, 1, 4),
        current=True,
    )

    outcome = render_historical_search(ui, dataset, provider=provider)

    assert outcome is not None
    assert len(provider.requests) == 1
    assert provider.requests[0].period == "current"
    assert len(ui.tables) == 2
    assert ui.tables[0][0]["data_type"] == "Historical PSX"
    provider_row = ui.tables[1][0]
    assert provider_row["data_type"] == "Provider-supplied current/live"
    assert provider_row["provider"] == "fixture-provider"
    assert provider_row["source"] == "fixture:provider/XYZ/close"
    assert provider_row["observation_time"] == "2024-01-05T11:00:00+00:00"
    assert provider_row["retrieved_at"] == "2024-01-05T11:02:00+00:00"
    assert "Current provider data" in ui.headings


def test_missing_local_symbol_shows_unavailable_provider_and_source_coverage() -> None:
    dataset = load_fixture_dataset()
    ui = FakeStreamlit(
        symbol="MISSING", start=date(2024, 1, 2), end=date(2024, 1, 4)
    )

    outcome = render_historical_search(ui, dataset, provider=None)

    assert outcome is not None
    assert outcome.historical.observations == ()
    assert isinstance(outcome.external, ExternalDataUnavailable)
    assert not ui.tables
    assert any("No local historical observations" in line for line in ui.infos)
    assert any("provider is not configured" in line for line in ui.warnings)
    assert any("Latest local data date: 2024-01-04" in line for line in ui.warnings)
    assert any("Local source coverage: 2024-01-02 through 2024-01-04" in line for line in ui.captions)
