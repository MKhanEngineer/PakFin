"""Unit tests for saved finding metadata and history routes."""

from __future__ import annotations

import api
from pakfin.memory import add_past_finding, load_memory


def test_saved_finding_persists_transcript_sources_trace_and_thread() -> None:
    entry = add_past_finding(
        question="What was HBL's close?",
        summary="HBL closed at 111.18 PKR.",
        status="complete",
        symbols=["HBL"],
        rendered="HBL closed at 111.18 PKR on 2024-01-31.",
        sources=["psx_monthly:HBL:2024-01"],
        tool_names=["historical_price_lookup"],
        model_calls=2,
        latency_s=1.25,
        thread_id="thread-123",
        finding_id="finding-1",
    )

    stored = load_memory()["past_findings"][0]
    assert stored["finding_id"] == "finding-1"
    assert stored["rendered"] == "HBL closed at 111.18 PKR on 2024-01-31."
    assert stored["sources"] == ["psx_monthly:HBL:2024-01"]
    assert stored["tool_names"] == ["historical_price_lookup"]
    assert stored["model_calls"] == 2
    assert stored["latency_s"] == 1.25
    assert stored["thread_id"] == "thread-123"
    assert entry["question"] == "What was HBL's close?"


def test_memory_routes_expose_selectable_saved_history_and_empty_transcript() -> None:
    add_past_finding(
        question="Gold signal?",
        summary="Bearish signal.",
        status="partial",
        rendered="Gold showed a bearish rule-based signal.",
        sources=["live_market:GC=F:2026-12-18"],
        tool_names=["live_market_signal"],
        model_calls=1,
        latency_s=2.5,
        thread_id="thread-gold",
        finding_id="finding-gold",
    )
    add_past_finding(
        question="Legacy saved question",
        summary="",
        status="complete",
        finding_id="finding-legacy",
    )

    memory = api.memory()
    by_id = {item["finding_id"]: item for item in memory["past_findings"]}

    assert by_id["finding-gold"]["thread_id"] == "thread-gold"
    assert by_id["finding-gold"]["sources"] == ["live_market:GC=F:2026-12-18"]
    assert by_id["finding-gold"]["tool_names"] == ["live_market_signal"]
    assert by_id["finding-gold"]["rendered"] == "Gold showed a bearish rule-based signal."
    assert by_id["finding-legacy"]["rendered"] == ""
    assert by_id["finding-legacy"]["sources"] == []

    selected = api.saved_finding("finding-gold")
    assert selected["finding"]["question"] == "Gold signal?"
    assert selected["finding"]["thread_id"] == "thread-gold"
