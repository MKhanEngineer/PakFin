"""Streamlit presentation and orchestration for historical price search."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from uuid import uuid4

from pakfin.data.csv_loader import HistoricalDataset
from pakfin.data.market_queries import PriceQueryResult, PriceQueryStatus, query_historical_prices
from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
    FinancialDataProvider,
)
from pakfin.schemas import DateRange
from pakfin.research.answer import format_research_answer, prepare_answer_for_display
from pakfin.tools.external_data import fetch_external_data


@dataclass(frozen=True)
class HistoricalSearchOutcome:
    """Local historical result and a separately labeled provider response."""

    historical: PriceQueryResult
    external: ExternalMarketResult | ExternalDataUnavailable | None
    current_requested: bool


def search_historical_prices(
    dataset: HistoricalDataset,
    symbol: str,
    start_date: date | str,
    end_date: date | str,
    *,
    provider: FinancialDataProvider | None = None,
    include_current_data: bool = False,
) -> HistoricalSearchOutcome:
    """Search local PSX data first, then query the optional provider when needed.

    Unobserved calendar dates inside source coverage remain visible as gaps. They
    do not alone trigger provider fallback because no trading calendar is
    available to distinguish non-session dates from missing observations.
    """

    historical = query_historical_prices(dataset, symbol, start_date, end_date)
    requested_period = historical.requested_period
    source_period = historical.source_period
    outside_source_coverage = source_period is not None and (
        requested_period.start < source_period.start
        or requested_period.end > source_period.end
    )
    local_result_missing = historical.status is not PriceQueryStatus.AVAILABLE
    if not (include_current_data or local_result_missing or outside_source_coverage):
        return HistoricalSearchOutcome(historical, None, False)

    period: DateRange | str = "current" if include_current_data else requested_period
    request = ExternalMarketRequest(
        request_id=str(uuid4()),
        symbol=historical.symbol,
        fields=("close",),
        period=period,
        requested_at=datetime.now(timezone.utc),
    )
    external = fetch_external_data(request, provider)
    return HistoricalSearchOutcome(historical, external, include_current_data)


def render_historical_search(
    st: object,
    dataset: HistoricalDataset,
    *,
    provider: FinancialDataProvider | None = None,
) -> HistoricalSearchOutcome | None:
    """Render the local-first search view using a Streamlit-compatible object."""

    default_symbol = dataset.symbols[0] if dataset.symbols else ""
    source_period = dataset.source_period
    default_start = source_period.start if source_period else date.today()
    default_end = source_period.end if source_period else date.today()

    st.title("Historical PSX price search")
    symbol = st.text_input("PSX symbol", value=default_symbol)
    start_date = st.date_input("Start date", value=default_start)
    end_date = st.date_input("End date", value=default_end)
    include_current = st.checkbox("Also request current provider data", value=False)

    if not st.button("Search prices"):
        return None

    try:
        outcome = search_historical_prices(
            dataset,
            symbol,
            start_date,
            end_date,
            provider=provider,
            include_current_data=include_current,
        )
    except ValueError as exc:
        st.error(str(exc))
        return None

    _render_outcome(st, dataset, outcome)
    return outcome


def render_research_ui(st: object, graph: object | None) -> dict[str, object] | None:
    """Render natural-language research through the injected LangGraph workflow."""

    st.title("PakFin financial research")
    question = st.text_area(
        "Ask a financial research question",
        height=120,
        placeholder="For example: What was ABC's closing price on 2 January 2024?",
    )
    if not st.button("Research"):
        return None
    if not isinstance(question, str) or not question.strip():
        st.warning("Enter a research question before submitting.")
        return None
    if graph is None or not callable(getattr(graph, "invoke", None)):
        st.error(
            "AI research could not initialize. Check that PAKFIN_CHAT_MODEL_PROVIDER, "
            "PAKFIN_CHAT_MODEL, and PAKFIN_LLM_API_KEY are set in your local .env and "
            "that the model integration is installed. The API key is checked when a "
            "research request is sent."
        )
        return None

    try:
        result = graph.invoke({"question": question})
    except Exception:
        st.error("The research workflow is unavailable. Please try again later.")
        return None
    if not isinstance(result, dict) or not isinstance(result.get("answer"), dict):
        st.error("The research workflow returned no structured answer.")
        return None

    answer = result["answer"]
    try:
        display_answer = prepare_answer_for_display(answer)
        rendered = format_research_answer(display_answer)
    except Exception:
        st.error("The research answer could not be validated safely and was withheld.")
        return None
    st.markdown(rendered)
    return display_answer.model_dump(mode="python")


def _render_outcome(st: object, dataset: HistoricalDataset, outcome: HistoricalSearchOutcome) -> None:
    local = outcome.historical
    st.subheader("Historical PSX observations")
    if dataset.source_period is not None:
        st.caption(
            "Local source coverage: "
            f"{dataset.source_period.start.isoformat()} through "
            f"{dataset.source_period.end.isoformat()}"
        )

    if local.observations:
        st.dataframe(
            [
                {
                    "data_type": "Historical PSX",
                    "symbol": observation.symbol,
                    "observation_date": observation.observation_date.isoformat(),
                    "open": observation.open,
                    "high": observation.high,
                    "low": observation.low,
                    "close": observation.close,
                    "volume": observation.volume,
                    "source": observation.source_id,
                }
                for observation in local.observations
            ],
            use_container_width=True,
        )
    else:
        st.info("No local historical observations were found for this symbol and period.")

    if local.unobserved_calendar_dates:
        dates = ", ".join(value.isoformat() for value in local.unobserved_calendar_dates)
        st.warning(
            "Unobserved calendar dates: "
            f"{dates}. These are not necessarily missed PSX trading sessions."
        )
    for note in local.notes:
        st.caption(note)

    external = outcome.external
    if external is None:
        return
    if isinstance(external, ExternalDataUnavailable):
        message = external.safe_message
        latest = local.source_period.end if local.source_period else None
        if latest:
            message += f" Latest local data date: {latest.isoformat()}."
        st.warning(message)
        return

    st.subheader(
        "Current provider data"
        if outcome.current_requested
        else "External provider data (separate from historical PSX)"
    )
    st.caption(
        f"Provider: {external.provider_id} · "
        f"Observation time: {external.observation_time.isoformat()} · "
        f"Retrieved at: {external.retrieved_at.isoformat()} · "
        f"Source: {external.source_uri_or_reference}"
    )
    if external.status is not ExternalMarketStatus.VALIDATED:
        message = f"Provider result status: {external.status.value}; value not used."
        latest = local.source_period.end if local.source_period else None
        if external.status is ExternalMarketStatus.UNAVAILABLE and latest:
            message += f" Latest local data date: {latest.isoformat()}."
        st.warning(message)
        return

    st.dataframe(
        [
            {
                "data_type": "Provider-supplied current/live" if outcome.current_requested else "Provider-supplied",
                "provider": external.provider_id,
                "symbol": external.symbol,
                "metric": external.metric,
                "value": external.value,
                "currency_or_unit": external.currency_or_unit,
                "observation_time": external.observation_time.isoformat(),
                "retrieved_at": external.retrieved_at.isoformat(),
                "source": external.source_uri_or_reference,
            }
        ],
        use_container_width=True,
    )
