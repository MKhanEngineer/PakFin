"""Streamlit presentation and orchestration for historical price search."""

from __future__ import annotations

from dataclasses import dataclass
from contextlib import nullcontext
from datetime import date, datetime, timezone
import html
import re
from typing import Any
from uuid import uuid4

from pakfin.data.csv_loader import HistoricalDataset
from pakfin.data.market_queries import PriceQueryResult, PriceQueryStatus, query_historical_prices
from pakfin.memory import add_past_finding, get_watched_symbols, record_feedback, set_watched_symbols
from pakfin.observability import PakFinCallbackHandler, RunTrace
from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
    FinancialDataProvider,
)
from pakfin.schemas import DateRange
from pakfin.research.answer import format_research_answer, prepare_answer_for_display
from pakfin.research.graph import is_conversation_question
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
    st.caption("Search the local PSX history dataset, with clearly labeled provider fallback when available.")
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

    _render_memory_sidebar(st)

    if hasattr(st, "session_state"):
        st.session_state.setdefault("thread_id", str(uuid4()))
        st.session_state.setdefault("chat_history", [])
        st.session_state.setdefault("last_trace", None)

    _render_chat_history(st)
    quick_prompts = [
        "Gold price & outlook",
        "Analyze HBL stock",
        "HBL performance in Jan 2024",
    ]
    selected_prompt = None
    if not getattr(st, "session_state", {}).get("chat_history") and hasattr(st, "columns"):
        for col, prompt in zip(st.columns(3), quick_prompts):
            if col.button(prompt, key="starter_" + str(quick_prompts.index(prompt)), type="secondary"):
                selected_prompt = {
                    quick_prompts[0]: "What is the current gold price and should I watch it?",
                    quick_prompts[1]: "Tell me about HBL stock",
                    quick_prompts[2]: "How did HBL perform in January 2024? Cite sources.",
                }[prompt]
    retry_question = None
    if hasattr(st, "session_state"):
        retry_question = st.session_state.pop("retry_question", None)
    question = retry_question or selected_prompt
    if question is None and hasattr(st, "chat_input"):
        question = st.chat_input("Ask about any PSX stock, gold, or market trend...")
    elif question is None:
        question = st.text_area("Ask a financial research question", height=100)
        if not st.button("Research"):
            return None
    if not question:
        return None
    if not isinstance(question, str) or not question.strip():
        st.warning("Enter a research question before submitting.")
        return None
    if graph is None or not callable(getattr(graph, "invoke", None)):
        st.error("Research is unavailable right now. Check PAKFIN_CHAT_MODEL_PROVIDER, PAKFIN_CHAT_MODEL, PAKFIN_LLM_API_KEY, and the model integration. The API key is checked when a research request is sent.")
        return None

    trace = RunTrace(question=question.strip())
    if hasattr(st, "chat_message"):
        with st.chat_message("user", avatar="👤"):
            st.markdown(question.strip())
    status_container = None
    if callable(getattr(st, "status", None)):
        status_container = st.status("Researching...", expanded=True)
        status_container.update(label="Planning your question...", state="running", expanded=True)
    progress = (lambda label: status_container.update(label=label, state="running", expanded=True)) if status_container else None
    callbacks = [PakFinCallbackHandler(trace, progress_callback=progress)]
    session_state = getattr(st, "session_state", None)
    thread_id = str(uuid4())
    if session_state is not None:
        try:
            thread_id = session_state.setdefault("thread_id", thread_id)
        except Exception:
            thread_id = getattr(session_state, "get", lambda *_: thread_id)("thread_id", thread_id)
    config = {"configurable": {"thread_id": thread_id}, "callbacks": callbacks}

    try:
        if callable(getattr(graph, "stream", None)) and status_container is not None:
            result = {}
            for event in graph.stream(
                {"question": question.strip()}, config=config, stream_mode="updates"
            ):
                if not isinstance(event, dict):
                    continue
                for node, update in event.items():
                    if node == "interpret":
                        status_container.update(label="Searching PSX historical data & ChromaDB…", state="running", expanded=True)
                    elif node == "collect":
                        status_container.update(label="Validating facts & grounding…", state="running", expanded=True)
                    elif node == "validate":
                        status_container.update(label="Writing grounded response…", state="running", expanded=True)
                    if isinstance(update, dict):
                        result.update(update)
        else:
            invoke = graph.invoke
            try:
                result = invoke({"question": question.strip()}, config=config)
            except TypeError:
                result = invoke({"question": question.strip()})
    except Exception:
        trace.finish()
        if status_container:
            status_container.update(label="Research could not be completed", state="error", expanded=False)
        if hasattr(st, "session_state"):
            st.session_state["last_trace"] = trace.to_dict()
        _render_trace(st, trace)
        st.error("The research workflow is unavailable. Please try again later.")
        return None
    trace.finish()
    if status_container:
        status_container.update(label=f"Researched in {trace.latency_seconds:.1f}s", state="complete", expanded=False)
    if hasattr(st, "session_state"):
        st.session_state["last_trace"] = trace.to_dict()

    if not isinstance(result, dict) or not isinstance(result.get("answer"), dict):
        st.error("The research workflow returned no structured answer.")
        return None

    answer = result["answer"]
    try:
        display_answer = prepare_answer_for_display(answer)
        rendered = _natural_answer(display_answer)
    except Exception:
        st.error("The research answer could not be validated safely and was withheld.")
        return None

    _record_turn(st, question=question.strip(), answer=display_answer, trace=trace.to_dict())
    if hasattr(st, "chat_message"):
        with st.chat_message("assistant", avatar="✨"):
            st.markdown(rendered)
    else:
        st.markdown(rendered)
    turn = st.session_state.get("chat_history", [])[-1] if hasattr(st, "session_state") and st.session_state.get("chat_history") else {"question": question.strip(), "rendered": rendered, "trace": trace.to_dict()}
    _render_action_bar(st, turn, len(st.session_state.get("chat_history", [])) - 1 if hasattr(st, "session_state") else 0)
    _render_saved_trace(st, turn.get("trace"))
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


def _render_memory_sidebar(st: object) -> None:
    if not hasattr(st, "sidebar"):
        return
    sidebar = st.sidebar
    sidebar.subheader("PakFin")
    if sidebar.button("New Chat", use_container_width=True):
        if hasattr(st, "session_state"):
            st.session_state["thread_id"] = str(uuid4())
            st.session_state["chat_history"] = []
            st.session_state["last_trace"] = None
    sidebar.caption("Your session is remembered while you chat.")
    sidebar.markdown("**Watched Symbols**")
    watched = get_watched_symbols()
    add_symbol = sidebar.text_input("Add symbol", placeholder="e.g. HBL", label_visibility="collapsed")
    if sidebar.button("Add", key="add_watched") and add_symbol.strip():
        watched = set_watched_symbols([*watched, add_symbol.strip()])
    if watched:
        chosen = sidebar.selectbox("Watched symbols", watched, label_visibility="collapsed") if hasattr(sidebar, "selectbox") else watched[0]
        if sidebar.button("Remove", key="remove_watched"):
            watched = set_watched_symbols([s for s in watched if s != chosen])
    for symbol in watched:
        sidebar.caption(f"· {symbol}")
    sidebar.markdown("**Saved Findings**")
    try:
        from pakfin.memory import load_memory

        past = load_memory().get("past_findings", [])
    except Exception:
        past = []
    clean_past = [item for item in past if isinstance(item, dict) and str(item.get("status", "")).lower() not in {"unavailable", "needs_clarification"} and not _looks_like_test_memory(item)]
    if clean_past:
        for item in clean_past[:5]:
            if not isinstance(item, dict):
                continue
            q = str(item.get("question", ""))[:60]
            sidebar.caption(q)


def _render_chat_history(st: object) -> None:
    history = []
    if hasattr(st, "session_state"):
        history = st.session_state.get("chat_history", [])
    if not history:
        return
    if hasattr(st, "chat_message"):
        for turn in history[-12:]:
            if not isinstance(turn, dict):
                continue
            with st.chat_message("user", avatar="👤"):
                st.markdown(str(turn.get("question", "")))
            with st.chat_message("assistant", avatar="✨"):
                st.markdown(str(turn.get("rendered", turn.get("summary", ""))))
            _render_action_bar(st, turn, history.index(turn))
            _render_saved_trace(st, turn.get("trace"))
        return
    st.subheader("Conversation (this session)")
    for turn in history[-6:]:
        if not isinstance(turn, dict):
            continue
        st.markdown(f"**You:** {turn.get('question','')}")
        st.markdown(str(turn.get("rendered", turn.get("summary", ""))))


def _render_trace(st: object, trace: RunTrace) -> None:
    expander = getattr(st, "expander", None)
    if expander is None:
        return
    _render_saved_trace(st, trace.to_dict())


def _render_saved_trace(st: object, data: Any) -> None:
    if not isinstance(data, dict):
        return
    expander = getattr(st, "expander", None)
    if expander is None:
        return
    with expander("Sources & Trace", expanded=False):
        sources = data.get("sources", [])
        if sources:
            st.markdown("**Sources**\n" + "\n".join(f"- {item}" for item in sources))
        st.caption(f"Latency: {data.get('latency_seconds', data.get('latency', '—'))}s · Model calls: {data.get('model_calls', '—')} · Tools: {', '.join(data.get('tool_names', data.get('tools', [])) or [])}")


def _render_action_bar(st: object, turn: dict[str, Any], index: int) -> None:
    """Render retry, response feedback, and browser clipboard actions."""
    columns = getattr(st, "columns", None)
    if not callable(columns):
        return
    turn_id = str(turn.setdefault("turn_id", uuid4()))
    cols = columns([0.6, 0.6, 0.6, 0.6, 6])
    if cols[0].button("↻", key=f"retry_{turn_id}", help="Retry this prompt"):
        if hasattr(st, "session_state"):
            st.session_state["retry_question"] = str(turn.get("question", ""))
            st.rerun()
    if cols[1].button("👍", key=f"like_{turn_id}", help="Like this response"):
        _save_feedback(st, turn, "like")
    if cols[2].button("👎", key=f"dislike_{turn_id}", help="Dislike this response"):
        _save_feedback(st, turn, "dislike")
    answer = html.escape(str(turn.get("rendered", turn.get("summary", ""))), quote=True)
    copy_html = (
        '<button class="pakfin-copy" title="Copy response" aria-label="Copy response" '
        'onclick="navigator.clipboard.writeText(this.nextElementSibling.value).then('
        "()=>{this.textContent='✓';setTimeout(()=>this.textContent='⧉',900)}"
        f')">⧉</button><textarea style="display:none">{answer}</textarea>'
    )
    html_method = getattr(cols[3], "html", None)
    if callable(html_method):
        html_method(copy_html, unsafe_allow_javascript=True)
    if turn.get("feedback"):
        cols[4].caption("Thanks for the feedback.")


def _save_feedback(st: object, turn: dict[str, Any], feedback: str) -> None:
    turn["feedback"] = feedback
    if hasattr(st, "session_state"):
        st.session_state["chat_history"] = st.session_state.get("chat_history", [])
    try:
        record_feedback(
            question=str(turn.get("question", "")),
            feedback=feedback,
            turn_id=str(turn.get("turn_id", "")),
        )
    except Exception:
        pass


def _record_turn(st: object, *, question: str, answer: Any, trace: dict[str, Any] | None = None) -> None:
    summary = getattr(answer, "summary", None) or (answer.get("summary") if isinstance(answer, dict) else "")
    status = getattr(answer, "status", None) or (answer.get("status") if isinstance(answer, dict) else "")
    # collect symbols from source refs/metadata if present
    symbols: list[str] = []
    try:
        refs = getattr(answer, "source_references", None) or answer.get("source_references", [])
        for ref in refs:
            sid = getattr(ref, "source_id", None) or (ref.get("source_id") if isinstance(ref, dict) else None)
            if isinstance(sid, str) and ":" in sid:
                # psx_monthly:SYMBOL:YYYY-MM
                parts = sid.split(":")
                if len(parts) >= 3 and parts[0].startswith("psx_monthly"):
                    symbols.append(parts[1])
    except Exception:
        pass
    if hasattr(st, "session_state"):
        history = st.session_state.setdefault("chat_history", [])
        try:
            rendered = _natural_answer(answer)
        except Exception:
            rendered = str(summary)
        sources = getattr(answer, "source_references", None) or (answer.get("source_references", []) if isinstance(answer, dict) else [])
        source_names = []
        for source in sources:
            sid = getattr(source, "source_id", None) or (source.get("source_id") if isinstance(source, dict) else None)
            if sid and sid not in source_names:
                source_names.append(str(sid))
        history.append({"turn_id": str(uuid4()), "question": question, "summary": summary, "status": str(status), "rendered": rendered, "trace": {**(trace or {}), "sources": source_names}})
        st.session_state["chat_history"] = history[-20:]
    try:
        if (
            str(status).lower() in {"complete", "partial"}
            and not _looks_like_test_memory({"question": question, "summary": summary, "status": status, "symbols": symbols})
            and not is_conversation_question(question)
        ):
            trace_data = trace or {}
            add_past_finding(
                question=question,
                summary=str(summary),
                status=str(status),
                symbols=symbols,
                rendered=rendered,
                sources=source_names,
                tool_names=list(trace_data.get("tool_names") or []),
                model_calls=int(trace_data.get("model_calls") or 0),
                latency_s=float(trace_data.get("latency_seconds") or 0.0),
                thread_id=str(st.session_state.get("thread_id")) if hasattr(st, "session_state") and st.session_state.get("thread_id") else None,
                finding_id=str(st.session_state.get("chat_history", history)[-1].get("turn_id")) if hasattr(st, "session_state") and st.session_state.get("chat_history") else None,
            )
    except Exception:
        # long-term memory is best-effort; never break the UI
        pass


def _response_key(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().casefold().strip(" .,!?:;—–-")


def _dedupe_response_parts(parts: list[Any]) -> list[str]:
    """Drop repeated paragraphs such as a disclaimer echoed as a limitation."""
    cleaned: list[str] = []
    seen: list[str] = []
    for part in parts:
        text = str(part).strip()
        if not text:
            continue
        key = _response_key(text)
        if not key:
            continue
        duplicate = False
        for existing in seen:
            if key == existing:
                duplicate = True
                break
            if len(key) > 24 and (key in existing or existing in key):
                duplicate = True
                break
        if duplicate:
            continue
        seen.append(key)
        cleaned.append(text)
    return cleaned


def _natural_answer(answer: Any) -> str:
    summary = getattr(answer, "summary", None) or (answer.get("summary") if isinstance(answer, dict) else "")
    clean_summary = str(summary).strip()
    if clean_summary.lower().startswith("takeaway:"):
        clean_summary = clean_summary[len("takeaway:"):].strip()
    summary_parts = re.split(r"\n\s*\n", clean_summary) if clean_summary else [""]
    lines = _dedupe_response_parts(summary_parts) or [clean_summary]
    findings = getattr(answer, "findings", None) or (answer.get("findings", []) if isinstance(answer, dict) else [])
    if clean_summary.lower() == "answer based on the collected research evidence." or any(
        (getattr(getattr(item, "kind", None), "value", None) or (item.get("kind") if isinstance(item, dict) else None)) == "assumption"
        for item in findings
    ):
        # Preserve complete detail when a synthesizer supplied no conversational summary.
        try:
            return format_research_answer(prepare_answer_for_display(answer))
        except Exception:
            pass
    # Surface the latest live quote plus support/resistance without dumping daily rows.
    live_labels = ("latest close", "30-day support", "30-day resistance")
    for label in live_labels:
        for finding in findings:
            claim = getattr(finding, "claim", None) or (finding.get("claim") if isinstance(finding, dict) else "")
            kind = getattr(getattr(finding, "kind", None), "value", None) or (finding.get("kind") if isinstance(finding, dict) else None)
            if kind in ("fact", "calculation") and claim and label in str(claim).lower():
                candidate = _dedupe_response_parts([*lines, str(claim)])
                if len(candidate) > len(lines):
                    lines = candidate
                break
    if not findings:
        status = getattr(getattr(answer, "status", None), "value", None) or (answer.get("status") if isinstance(answer, dict) else None)
        if status == "needs_clarification":
            candidate = _dedupe_response_parts(
                [*lines, "A clarification will help me answer accurately."]
            )
            if len(candidate) > len(lines):
                lines = candidate
        unavailable = getattr(answer, "unavailable_items", None) or (answer.get("unavailable_items", []) if isinstance(answer, dict) else [])
        limitations = getattr(answer, "limitations", None) or (answer.get("limitations", []) if isinstance(answer, dict) else [])
        details = [str(item) for item in [*unavailable, *limitations] if item]
        added = 0
        for detail in details:
            candidate = _dedupe_response_parts([*lines, detail])
            if len(candidate) > len(lines):
                lines = candidate
                added += 1
                if added >= 3:
                    break
    if len(lines) == 1 and not lines[0]:
        return "I couldn't find enough verified information to answer that yet."
    return "\n\n".join(lines)


def _looks_like_test_memory(item: dict[str, Any]) -> bool:
    text = " ".join(str(item.get(key, "")) for key in ("question", "summary", "status", "symbols")).lower()
    return any(token in text for token in ("abc", "test", "fixture", "unit-test", "unit test"))
