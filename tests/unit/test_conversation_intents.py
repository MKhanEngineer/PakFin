"""Unit tests for deterministic greeting and off-topic handling."""

from __future__ import annotations

import pytest

from pakfin.research.graph import build_research_graph, conversation_intent, is_conversation_question


def _conversation_graph():
    def fail(*args, **kwargs):
        raise AssertionError("financial pipeline should not run for conversation intents")

    return build_research_graph(
        interpreter=fail,
        tools={},
        evidence_validator=fail,
        answer_generator=fail,
    )


def test_greeting_returns_warm_reply_without_financial_pipeline() -> None:
    graph = _conversation_graph()

    result = graph.invoke({"question": "hi how are you"})

    answer = result["answer"]
    assert answer["status"] == "complete"
    assert "I'm PakFin" in answer["summary"]
    assert "PSX" in answer["summary"]
    assert answer["findings"] == []
    assert answer["source_references"] == []
    assert "planner:conversation" in result["trace_steps"]
    assert is_conversation_question("hi how are you")


def test_off_topic_request_returns_polite_financial_focus_reply() -> None:
    graph = _conversation_graph()

    result = graph.invoke({"question": "give me a biryani recipe"})

    answer = result["answer"]
    assert answer["status"] == "unavailable"
    assert "focused specifically on financial research" in answer["summary"]
    assert answer["findings"] == []
    assert answer["source_references"] == []
    assert conversation_intent("give me a biryani recipe")[0] == "off_topic"


@pytest.mark.parametrize(
    "question",
    [
        "What was HBL's exact net profit in Q3 2025, and what will its stock price be next month?",
        "What is the current gold price, support/resistance, and technical signal right now?",
        "hi, what is the current gold price?",
    ],
)
def test_genuine_financial_questions_are_not_classified_as_conversation(question: str) -> None:
    assert not is_conversation_question(question)
