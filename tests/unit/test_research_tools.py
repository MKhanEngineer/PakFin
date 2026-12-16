"""T025 contract tests for the LangChain-compatible research tools."""

from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from pakfin.data.csv_loader import load_historical_dataset
from pakfin.providers.financial_data import ExternalMarketResult, ExternalMarketStatus


FIXTURE = Path(__file__).parents[1] / "fixtures" / "psx_prices_valid.csv"


def build_tools(dataset, *, document_retriever, provider=None):
    """Load the planned T032 tool builder with a clear pre-implementation failure."""
    from pakfin.tools import research_tools

    builder = getattr(research_tools, "build_research_tools", None)
    assert callable(builder), "T032 must expose build_research_tools(...)"
    tools = builder(
        dataset,
        document_retriever=document_retriever,
        provider=provider,
    )
    return {tool.name: tool for tool in tools}


class FakeDocumentRetriever:
    def __init__(self, records=None, error: Exception | None = None) -> None:
        self.records = records or []
        self.error = error
        self.calls: list[dict[str, object]] = []

    def search(self, *, question: str, symbols=None, date_range=None):
        self.calls.append(
            {"question": question, "symbols": symbols, "date_range": date_range}
        )
        if self.error:
            raise self.error
        return self.records


class FakeProvider:
    provider_id = "fixture-market"

    def __init__(self) -> None:
        self.requests = []

    def fetch(self, request):
        self.requests.append(request)
        return ExternalMarketResult(
            provider_id=self.provider_id,
            symbol=request.symbol,
            metric=request.fields[0],
            value="12.34",
            currency_or_unit="PKR/share",
            observation_time=datetime(2024, 1, 3, 9, tzinfo=timezone.utc),
            retrieved_at=datetime(2024, 1, 3, 9, 2, tzinfo=timezone.utc),
            source_uri_or_reference="fixture-provider:ABC:close",
            status=ExternalMarketStatus.VALIDATED,
        )


def test_historical_tool_validates_inputs_and_returns_exact_fixture_observation() -> None:
    dataset = load_historical_dataset(FIXTURE)
    tools = build_tools(dataset, document_retriever=FakeDocumentRetriever())
    tool = tools["historical_price_lookup"]

    result = tool.invoke(
        {"symbol": "abc", "start_date": "2024-01-02", "end_date": "2024-01-02"}
    )

    assert result["symbol"] == "ABC"
    assert result["observations"][0]["observation_date"] == "2024-01-02"
    assert result["observations"][0]["close"] == "11.75"
    assert result["observations"][0]["source_id"].startswith(
        "psx_prices_valid.csv:row:2:ABC:2024-01-02"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"symbol": "", "start_date": "2024-01-02", "end_date": "2024-01-02"},
        {"symbol": "ABC", "start_date": "2024-01-03", "end_date": "2024-01-02"},
        {"symbol": "ABC", "start_date": "not-a-date", "end_date": "2024-01-02"},
        {"symbol": "ABC", "start_date": "2024-01-02"},
    ],
)
def test_historical_tool_rejects_empty_invalid_or_incomplete_inputs(payload) -> None:
    dataset = load_historical_dataset(FIXTURE)
    tool = build_tools(dataset, document_retriever=FakeDocumentRetriever())[
        "historical_price_lookup"
    ]

    with pytest.raises((ValueError, TypeError)):
        tool.invoke(payload)


def test_document_tool_passes_explicit_question_and_filters_to_fake_retriever() -> None:
    dataset = load_historical_dataset(FIXTURE)
    chunk = {
        "chunk_id": "report-1:p4:chunk-1",
        "document_id": "report-1",
        "text": "Revenue increased during the reporting period.",
        "page_number": 4,
        "section_path": "Operating Results",
    }
    retriever = FakeDocumentRetriever(records=[chunk])
    tool = build_tools(dataset, document_retriever=retriever)[
        "financial_document_search"
    ]

    result = tool.invoke(
        {
            "question": "What does the report say about revenue?",
            "symbols": ["ABC"],
            "date_range": {"start": "2023-01-01", "end": "2023-12-31"},
        }
    )

    assert retriever.calls == [
        {
            "question": "What does the report say about revenue?",
            "symbols": ["ABC"],
            "date_range": {"start": "2023-01-01", "end": "2023-12-31"},
        }
    ]
    assert result[0]["chunk_id"] == "report-1:p4:chunk-1"
    assert result[0]["page_number"] == 4


def test_document_tool_rejects_empty_question_and_discloses_retrieval_failure() -> None:
    dataset = load_historical_dataset(FIXTURE)
    retriever = FakeDocumentRetriever(error=RuntimeError("private backend detail"))
    tool = build_tools(dataset, document_retriever=retriever)[
        "financial_document_search"
    ]

    with pytest.raises((ValueError, TypeError)):
        tool.invoke({"question": "  "})

    with pytest.raises((ValueError, RuntimeError)) as exc_info:
        tool.invoke({"question": "Find the audited revenue."})
    assert "private backend detail" not in str(exc_info.value)


def test_provider_tool_uses_fake_provider_and_preserves_provenance() -> None:
    dataset = load_historical_dataset(FIXTURE)
    provider = FakeProvider()
    tool = build_tools(
        dataset,
        document_retriever=FakeDocumentRetriever(),
        provider=provider,
    )["external_market_lookup"]

    result = tool.invoke(
        {"symbol": "ABC", "metrics": ["close"], "period": "current"}
    )

    assert len(provider.requests) == 1
    assert provider.requests[0].symbol == "ABC"
    assert provider.requests[0].fields == ("close",)
    assert provider.requests[0].period == "current"
    assert result["provider_id"] == "fixture-market"
    assert result["source_uri_or_reference"] == "fixture-provider:ABC:close"
    assert result["observation_time"] == "2024-01-03T09:00:00+00:00"
    assert result["retrieved_at"] == "2024-01-03T09:02:00+00:00"


def test_provider_tool_validates_metric_and_returns_safe_no_provider_outcome() -> None:
    dataset = load_historical_dataset(FIXTURE)
    tools = build_tools(dataset, document_retriever=FakeDocumentRetriever())
    tool = tools["external_market_lookup"]

    with pytest.raises((ValueError, TypeError)):
        tool.invoke({"symbol": "ABC", "metrics": [], "period": "current"})

    unavailable = tool.invoke(
        {"symbol": "ABC", "metrics": ["close"], "period": "current"}
    )
    assert unavailable["status"] == "unavailable"
    assert "value" not in unavailable
    assert "not configured" in unavailable["safe_message"].lower()


def test_provider_tool_rejects_unsupported_period_shape() -> None:
    dataset = load_historical_dataset(FIXTURE)
    tool = build_tools(
        dataset,
        document_retriever=FakeDocumentRetriever(),
        provider=FakeProvider(),
    )["external_market_lookup"]

    with pytest.raises((ValueError, TypeError)):
        tool.invoke({"symbol": "ABC", "metrics": ["close"], "period": "forever"})
