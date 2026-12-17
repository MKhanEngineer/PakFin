"""T026 integration contract for the single US2 LangGraph workflow."""

from collections.abc import Callable

from pakfin.schemas import DateRange


def build_graph(
    *, interpreter, tools, evidence_validator, answer_generator,
    default_historical_period: DateRange | None = None,
    known_symbols=None,
):
    """Load the planned T033 graph builder with explicit fake dependencies."""
    from pakfin.research import graph

    builder = getattr(graph, "build_research_graph", None)
    assert callable(builder), "T033 must expose build_research_graph(...)"
    return builder(
        interpreter=interpreter,
        tools=tools,
        evidence_validator=evidence_validator,
        answer_generator=answer_generator,
        default_historical_period=default_historical_period,
        known_symbols=known_symbols,
    )


class FakeInterpreter:
    """Return deterministic interpretation state for each integration case."""

    def __init__(self, interpretations: dict[str, dict[str, object]]) -> None:
        self.interpretations = interpretations
        self.questions: list[str] = []

    def __call__(self, question: str) -> dict[str, object]:
        self.questions.append(question)
        return {"question": question, **self.interpretations[question]}


class FakeTool:
    def __init__(
        self,
        name: str,
        result: dict[str, object] | Exception,
        *,
        on_call: Callable[[str, dict[str, object]], None] | None = None,
    ) -> None:
        self.name = name
        self.result = result
        self.on_call = on_call
        self.calls: list[dict[str, object]] = []

    def invoke(self, payload: dict[str, object]) -> dict[str, object]:
        self.calls.append(payload)
        if self.on_call:
            self.on_call(self.name, payload)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FakeEvidenceValidator:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls: list[dict[str, object]] = []

    def __call__(self, candidate: dict[str, object]) -> dict[str, object]:
        self.events.append("evidence")
        self.calls.append(candidate)
        if candidate.get("reject_evidence"):
            raise ValueError("candidate evidence could not be validated")
        return {
            **candidate,
            "findings": list(candidate.get("findings", [])),
            "source_references": list(candidate.get("source_references", [])),
        }


class FakeAnswerGenerator:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls: list[dict[str, object]] = []

    def __call__(self, validated: dict[str, object]) -> dict[str, object]:
        self.events.append("answer")
        self.calls.append(validated)
        return {
            "request_id": validated["request_id"],
            "status": validated.get("status", "complete"),
            "summary": "Answer composed from validated evidence.",
            "findings": validated.get("findings", []),
            "source_references": validated.get("source_references", []),
            "unavailable_items": validated.get("unavailable_items", []),
            "limitations": validated.get("limitations", []),
        }


def fixture_graph(
    interpretation: dict[str, object],
    *,
    question: str = "fixture question",
    fail_tool: str | None = None,
    known_symbols=None,
):
    events: list[str] = []
    interpreter = FakeInterpreter({question: interpretation})

    def tool(name: str, result: dict[str, object]) -> FakeTool:
        outcome: dict[str, object] | Exception = (
            RuntimeError(f"{name} unavailable") if fail_tool == name else result
        )
        return FakeTool(
            name,
            outcome,
            on_call=lambda called, _: events.append(called),
        )

    tools = {
        "historical_price_lookup": tool(
            "historical_price_lookup",
            {
                "findings": [{"finding_id": "price-1", "kind": "fact", "source_ids": ["psx:row:2"]}],
                "source_references": [{"source_id": "psx:row:2", "source_type": "historical_market"}],
            },
        ),
        "financial_document_search": tool(
            "financial_document_search",
            {
                "findings": [{"finding_id": "document-1", "kind": "fact", "source_ids": ["report:p4"]}],
                "source_references": [{"source_id": "report:p4", "source_type": "financial_document"}],
            },
        ),
        "live_market_signal": tool(
            "live_market_signal",
            {
                "findings": [{"finding_id": "signal-1", "kind": "fact", "source_ids": ["live:GC=F"]}],
                "source_references": [{"source_id": "live:GC=F", "source_type": "external_market"}],
            },
        ),
        "external_market_lookup": tool(
            "external_market_lookup",
            {
                "findings": [{"finding_id": "live-1", "kind": "fact", "source_ids": ["provider:ABC"]}],
                "source_references": [{"source_id": "provider:ABC", "source_type": "external_market"}],
            },
        ),
    }
    evidence_validator = FakeEvidenceValidator(events)
    answer_generator = FakeAnswerGenerator(events)
    graph = build_graph(
        interpreter=interpreter,
        tools=tools,
        evidence_validator=evidence_validator,
        answer_generator=answer_generator,
        known_symbols=known_symbols,
    )
    return graph, question, tools, evidence_validator, answer_generator, events


def invoke(graph, question: str):
    return graph.invoke({"question": question})


def test_historical_request_routes_only_to_structured_price_tool_and_validates_before_answer() -> None:
    graph, question, tools, evidence, answer, events = fixture_graph(
        {"request_id": "req-1", "intent": "historical_prices", "symbols": ["ABC"], "source_requirements": ["historical_market"]}
    )

    result = invoke(graph, question)

    assert len(tools["historical_price_lookup"].calls) == 1
    assert tools["financial_document_search"].calls == []
    assert tools["external_market_lookup"].calls == []
    assert evidence.calls
    assert answer.calls
    assert events.index("evidence") < events.index("answer")
    assert result["answer"]["source_references"][0]["source_id"] == "psx:row:2"


def test_undated_historical_request_uses_local_source_coverage_as_default_period() -> None:
    graph, question, tools, evidence, _, _ = fixture_graph(
        {
            "request_id": "req-undated",
            "intent": "historical_prices",
            "symbols": ["MEBL"],
            "date_range": None,
            "source_requirements": ["historical_market"],
        }
    )
    # Rebuild with the period available from the configured local dataset.
    graph = build_graph(
        interpreter=FakeInterpreter(
            {
                question: {
                    "request_id": "req-undated",
                    "intent": "historical_prices",
                    "symbols": ["MEBL"],
                    "date_range": None,
                    "source_requirements": ["historical_market"],
                }
            }
        ),
        tools=tools,
        evidence_validator=evidence,
        answer_generator=FakeAnswerGenerator([]),
        default_historical_period=DateRange(start="2024-01-02", end="2024-12-31"),
    )

    result = invoke(graph, question)

    assert tools["historical_price_lookup"].calls == [
        {
            "symbol": "MEBL",
            "start_date": "2024-01-02",
            "end_date": "2024-12-31",
        }
    ]
    assert evidence.calls[0]["coverage"]["requested_period"] == {
        "start": "2024-01-02",
        "end": "2024-12-31",
    }
    assert result["answer"]["status"] == "complete"


def test_document_request_routes_to_document_retriever_with_question_and_filters() -> None:
    graph, question, tools, _, _, _ = fixture_graph(
        {
            "request_id": "req-2",
            "intent": "report",
            "symbols": ["ABC"],
            "source_requirements": ["financial_document"],
        }
    )

    result = invoke(graph, question)

    assert tools["financial_document_search"].calls == [
        {"question": question, "symbols": ["ABC"], "date_range": None}
    ]
    assert tools["historical_price_lookup"].calls == []
    assert result["answer"]["findings"][0]["finding_id"] == "document-1"


def test_mixed_request_collects_both_sources_before_evidence_validation() -> None:
    graph, question, tools, evidence, answer, events = fixture_graph(
        {
            "request_id": "req-3",
            "intent": "research",
            "symbols": ["ABC"],
            "source_requirements": ["historical_market", "financial_document"],
        }
    )

    result = invoke(graph, question)

    assert len(tools["historical_price_lookup"].calls) == 1
    assert len(tools["financial_document_search"].calls) == 1
    assert tools["external_market_lookup"].calls == []
    assert len(evidence.calls[0]["findings"]) == 2
    assert len(evidence.calls[0]["source_references"]) == 2
    assert events.index("historical_price_lookup") < events.index("evidence")
    assert events.index("financial_document_search") < events.index("evidence")
    assert events.index("evidence") < events.index("answer")
    assert len(result["answer"]["source_references"]) == 2


def test_ambiguous_request_returns_clarification_without_running_tools() -> None:
    graph, question, tools, evidence, answer, _ = fixture_graph(
        {
            "request_id": "req-4",
            "intent": "research",
            "needs_clarification": True,
            "clarification": "Which ABC company and date range do you mean?",
            "source_requirements": [],
        }
    )

    result = invoke(graph, question)

    assert all(not tool.calls for tool in tools.values())
    assert evidence.calls == []
    assert answer.calls == []
    assert result["answer"]["status"] == "needs_clarification"
    assert result["answer"]["limitations"]


def test_personalized_investment_instruction_gets_non_advice_response_without_tools() -> None:
    question = "Should I buy ABC for a guaranteed return?"
    graph, _, tools, evidence, answer, _ = fixture_graph(
        {
            "request_id": "req-advice",
            "intent": "research",
            "investment_advice_requested": True,
            "source_requirements": ["historical_market", "financial_document"],
        }
    )
    graph = build_graph(
        interpreter=FakeInterpreter(
            {
                question: {
                    "request_id": "req-advice",
                    "intent": "research",
                    "investment_advice_requested": True,
                    "source_requirements": ["historical_market", "financial_document"],
                }
            }
        ),
        tools=tools,
        evidence_validator=evidence,
        answer_generator=answer,
    )

    result = invoke(graph, question)

    assert all(not tool.calls for tool in tools.values())
    assert evidence.calls == []
    assert answer.calls == []
    assert result["answer"]["status"] == "unavailable"
    assert "not personalized investment advice" in result["answer"]["summary"]


def test_optional_provider_failure_preserves_valid_local_evidence_as_partial() -> None:
    graph, question, tools, evidence, answer, _ = fixture_graph(
        {
            "request_id": "req-5",
            "intent": "research",
            "symbols": ["ABC"],
            "source_requirements": ["historical_market", "external_market"],
        },
        fail_tool="external_market_lookup",
    )

    result = invoke(graph, question)

    assert len(tools["historical_price_lookup"].calls) == 1
    assert len(tools["external_market_lookup"].calls) == 1
    assert answer.calls
    assert result["answer"]["status"] == "partial"
    assert result["answer"]["source_references"][0]["source_id"] == "psx:row:2"
    assert result["answer"]["unavailable_items"]
    assert evidence.calls[0]["findings"][0]["finding_id"] == "price-1"


def test_unavailable_required_sources_produce_clear_unavailable_answer() -> None:
    graph, question, tools, evidence, answer, _ = fixture_graph(
        {
            "request_id": "req-6",
            "intent": "report",
            "source_requirements": ["financial_document"],
        },
        fail_tool="financial_document_search",
    )

    result = invoke(graph, question)

    assert len(tools["financial_document_search"].calls) == 1
    assert evidence.calls and evidence.calls[0]["findings"] == []
    assert answer.calls
    assert result["answer"]["status"] == "unavailable"
    assert result["answer"]["unavailable_items"]


def test_evidence_validation_failure_blocks_answer_handoff() -> None:
    graph, question, tools, _, answer, _ = fixture_graph(
        {
            "request_id": "req-7",
            "intent": "historical_prices",
            "source_requirements": ["historical_market"],
        }
    )
    graph_with_rejecting_evidence = build_graph(
        interpreter=FakeInterpreter(
            {question: {"request_id": "req-7", "intent": "historical_prices", "source_requirements": ["historical_market"]}}
        ),
        tools=tools,
        evidence_validator=lambda _: (_ for _ in ()).throw(ValueError("unsupported source")),
        answer_generator=answer,
    )

    result = invoke(graph_with_rejecting_evidence, question)

    assert answer.calls == []
    assert result["answer"]["status"] == "unavailable"
    assert result["answer"]["unavailable_items"]


def test_tool_failure_does_not_leak_raw_exception_detail() -> None:
    graph, question, tools, _, answer, _ = fixture_graph(
        {
            "request_id": "req-8",
            "intent": "report",
            "source_requirements": ["financial_document"],
        },
        fail_tool="financial_document_search",
    )
    # Replace the retriever exception with a sensitive backend message.
    tools["financial_document_search"].result = RuntimeError("secret=do-not-display")

    result = invoke(graph, question)

    assert answer.calls
    assert result["answer"]["status"] == "unavailable"
    assert "do-not-display" not in repr(result["answer"])


def test_gold_query_routes_to_live_market_signal() -> None:
    question = "What is the current gold price, support/resistance, and technical signal right now?"
    graph, _, tools, evidence, answer, events = fixture_graph(
        {"request_id": "req-gold", "intent": "research", "source_requirements": []},
        question=question,
    )

    result = invoke(graph, question)

    assert tools["live_market_signal"].calls == [{"symbol": "gold"}]
    assert tools["historical_price_lookup"].calls == []
    assert tools["financial_document_search"].calls == []
    assert tools["external_market_lookup"].calls == []
    assert "live_market_signal" in events
    assert evidence.calls and answer.calls
    assert result["answer"]["source_references"][0]["source_id"] == "live:GC=F"


def test_hbl_current_levels_query_routes_to_live_and_historical_tools() -> None:
    question = "Analyze HBL stock with current price levels, trend, and historical context."
    graph, _, tools, evidence, answer, _ = fixture_graph(
        {
            "request_id": "req-hbl-live",
            "intent": "research",
            "symbols": ["HBL"],
            "source_requirements": ["historical_market"],
        },
        question=question,
    )

    result = invoke(graph, question)

    assert tools["live_market_signal"].calls == [{"symbol": "HBL"}]
    assert tools["historical_price_lookup"].calls == [{"symbol": "HBL"}]
    assert evidence.calls and answer.calls
    assert {source["source_id"] for source in result["answer"]["source_references"]} == {
        "psx:row:2",
        "live:GC=F",
    }


def test_ticker_outside_historical_csv_routes_to_live_market_signal() -> None:
    question = "What is AAPL trading at?"
    graph, _, tools, _, _, _ = fixture_graph(
        {"request_id": "req-aapl", "intent": "research", "source_requirements": []},
        question=question,
        known_symbols=["HBL"],
    )

    invoke(graph, question)

    assert tools["live_market_signal"].calls == [{"symbol": "AAPL"}]
    assert tools["historical_price_lookup"].calls == []
