"""LangChain tools over PakFin's structured data and provider boundaries."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator

from pakfin.analysis.signals import DISCLAIMER, compute_signals
from pakfin.data.market_queries import query_historical_prices
from pakfin.data.csv_loader import HistoricalDataset
from pakfin.providers.live_market import fetch_live_market
from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    FinancialDataProvider,
)
from pakfin.schemas import DateRange
from pakfin.tools.external_data import fetch_external_data


class _RecordedResearchTool(BaseTool):
    """BaseTool adapter that retains validated invocation inputs."""

    _delegate: BaseTool = PrivateAttr()
    _calls: list[dict[str, object]] = PrivateAttr(default_factory=list)

    def __init__(self, delegate: BaseTool) -> None:
        super().__init__(
            name=delegate.name,
            description=delegate.description,
            args_schema=delegate.args_schema,
        )
        self._delegate = delegate

    @property
    def calls(self) -> list[dict[str, object]]:
        return self._calls

    def _run(self, **kwargs: object) -> object:
        self._calls.append(dict(kwargs))
        return self._delegate.invoke(kwargs)

    async def _arun(self, **kwargs: object) -> object:
        self._calls.append(dict(kwargs))
        return await self._delegate.ainvoke(kwargs)


class HistoricalPriceInput(BaseModel):
    """Symbol and inclusive ISO date range for a local PSX history lookup."""

    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    start_date: str
    end_date: str

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        return DateRange(start=value, end=value).start.isoformat()


class DocumentSearchInput(BaseModel):
    """Question and optional issuer/period filters for the retriever boundary."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    symbols: list[str] | None = None
    date_range: DateRange | None = None

    @field_validator("question", mode="before")
    @classmethod
    def normalize_question(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("symbols", mode="before")
    @classmethod
    def normalize_symbols(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, (list, tuple)):
            return value
        symbols: list[str] = []
        for symbol in value:
            if not isinstance(symbol, str) or not symbol.strip():
                raise ValueError("symbols must contain non-empty strings")
            symbols.append(symbol.strip().upper())
        return symbols


class LiveMarketInput(BaseModel):
    """Symbol or asset alias for a live quote and deterministic signal."""

    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ExternalMarketInput(BaseModel):
    """Requested market metrics and period for the optional provider boundary."""

    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    metrics: list[str] = Field(min_length=1)
    period: DateRange | Literal["current"]

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("metrics", mode="before")
    @classmethod
    def normalize_metrics(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            metrics: list[str] = []
            for metric in value:
                if not isinstance(metric, str) or not metric.strip():
                    raise ValueError("metrics must contain non-empty strings")
                metrics.append(metric.strip())
            if len(set(metrics)) != len(metrics):
                raise ValueError("metrics must not contain duplicates")
            return metrics
        return value


def build_research_tools(
    dataset: HistoricalDataset,
    *,
    document_retriever: object,
    provider: FinancialDataProvider | None = None,
    live_market_fetcher: Callable[..., Any] | None = None,
    signal_computer: Callable[[list[Any]], dict[str, Any]] | None = None,
) -> list[BaseTool]:
    """Build validated research tools using injected, testable service boundaries."""

    @tool("historical_price_lookup", args_schema=HistoricalPriceInput)
    def historical_price_lookup(
        symbol: str, start_date: str, end_date: str
    ) -> dict[str, object]:
        """Look up exact local PSX observations for a symbol and inclusive date range."""
        result = query_historical_prices(dataset, symbol, start_date, end_date)
        return {
            "symbol": result.symbol,
            "status": result.status.value,
            "requested_period": result.requested_period.model_dump(mode="json"),
            "source_period": (
                result.source_period.model_dump(mode="json")
                if result.source_period
                else None
            ),
            "actual_period": (
                result.actual_period.model_dump(mode="json")
                if result.actual_period
                else None
            ),
            "observations": [
                observation.model_dump(mode="json")
                for observation in result.observations
            ],
            "unobserved_calendar_dates": [
                day.isoformat() for day in result.unobserved_calendar_dates
            ],
            "notes": list(result.notes),
        }

    @tool("financial_document_search", args_schema=DocumentSearchInput)
    def financial_document_search(
        question: str,
        symbols: list[str] | None = None,
        date_range: DateRange | None = None,
    ) -> list[dict[str, object]]:
        """Search the injected financial-document retriever; preserve chunk metadata."""
        search = getattr(document_retriever, "search", None)
        if not callable(search):
            raise ValueError("document retriever is not configured")
        try:
            records = search(
                question=question,
                symbols=symbols,
                date_range=(
                    date_range.model_dump(mode="json") if date_range is not None else None
                ),
            )
        except Exception:
            raise RuntimeError("Financial document retrieval failed safely.") from None
        if records is None:
            return []
        if not isinstance(records, (list, tuple)):
            raise ValueError("document retriever must return a sequence of records")
        return [_record_as_dict(record) for record in records]

    @tool("live_market_signal", args_schema=LiveMarketInput)
    def live_market_signal(symbol: str) -> dict[str, object]:
        """Fetch a live or cached quote and compute deterministic technical signals."""
        quote_: Any
        try:
            fetcher = live_market_fetcher or fetch_live_market
            quote_ = fetcher(symbol)
            if hasattr(quote_, "model_dump"):
                quote_ = quote_.model_dump(mode="json")
            if not isinstance(quote_, dict):
                raise ValueError("live market fetcher returned an invalid result")
            if quote_.get("source") not in ("yfinance_live", "cache_fallback"):
                return _unavailable_live_signal(symbol, quote_)
            history = quote_.get("history") or []
            computer = signal_computer or compute_signals
            signals = computer(history)
            if hasattr(signals, "model_dump"):
                signals = signals.model_dump(mode="json")
            if not isinstance(signals, dict) or signals.get("latest_close") is None:
                return _unavailable_live_signal(symbol, quote_)
        except Exception:
            return _unavailable_live_signal(symbol, {})

        return {
            "symbol": quote_.get("symbol") or symbol,
            "ticker": quote_.get("ticker") or symbol,
            "source": quote_.get("source"),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "as_of": quote_.get("as_of"),
            "latest_close": signals.get("latest_close"),
            "previous_close": signals.get("previous_close"),
            "daily_change_pct": signals.get("daily_change_pct"),
            "sma_20": signals.get("sma_20"),
            "sma_50": signals.get("sma_50"),
            "rsi_14": signals.get("rsi_14"),
            "support_30d": signals.get("support_30d"),
            "resistance_30d": signals.get("resistance_30d"),
            "trend": signals.get("trend"),
            "signal": signals.get("signal"),
            "reasons": list(signals.get("reasons") or []),
            "currency": quote_.get("currency"),
            "disclaimer": signals.get("disclaimer") or DISCLAIMER,
            "pkr_per_usd": quote_.get("pkr_per_usd"),
            "latest_close_pkr_approx": quote_.get("latest_close_pkr_approx"),
            "error": quote_.get("error"),
        }

    @tool("external_market_lookup", args_schema=ExternalMarketInput)
    def external_market_lookup(
        symbol: str,
        metrics: list[str],
        period: DateRange | Literal["current"],
    ) -> dict[str, object]:
        """Request optional market data and preserve provider status and provenance."""
        request = ExternalMarketRequest(
            request_id=str(uuid4()),
            symbol=symbol,
            fields=tuple(metrics),
            period=period,
            requested_at=datetime.now(timezone.utc),
        )
        result = fetch_external_data(request, provider)
        payload = result.model_dump(mode="json")
        if not isinstance(result, ExternalDataUnavailable):
            payload["observation_time"] = result.observation_time.isoformat()
            payload["retrieved_at"] = result.retrieved_at.isoformat()
        return payload

    return [
        _RecordedResearchTool(research_tool)
        for research_tool in (
            historical_price_lookup,
            financial_document_search,
            live_market_signal,
            external_market_lookup,
        )
    ]


def _unavailable_live_signal(symbol: str, quote: Mapping[str, Any]) -> dict[str, object]:
    return {
        "symbol": quote.get("symbol") or symbol,
        "ticker": quote.get("ticker") or symbol,
        "source": "unavailable",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "as_of": quote.get("as_of"),
        "latest_close": None,
        "previous_close": None,
        "daily_change_pct": None,
        "sma_20": None,
        "sma_50": None,
        "rsi_14": None,
        "support_30d": None,
        "resistance_30d": None,
        "trend": None,
        "signal": None,
        "reasons": [],
        "currency": quote.get("currency"),
        "disclaimer": DISCLAIMER,
        "pkr_per_usd": None,
        "latest_close_pkr_approx": None,
        "error": quote.get("error") or "Live market data is unavailable.",
    }


def _record_as_dict(record: object) -> dict[str, object]:
    if isinstance(record, BaseModel):
        return record.model_dump(mode="json")
    if isinstance(record, dict):
        return dict(record)
    if hasattr(record, "model_dump"):
        dumped = record.model_dump(mode="json")
        if isinstance(dumped, dict):
            return dumped
    raise ValueError("document retriever returned an unsupported record")
