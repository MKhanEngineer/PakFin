"""Unit tests for deterministic greeting and off-topic handling."""

from __future__ import annotations

import pytest

from pakfin.research.graph import (
    _OFF_TOPIC_REPLY,
    build_research_graph,
    conversation_intent,
    is_conversation_question,
)
from pakfin.ui.views import _natural_answer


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
    assert answer["summary"] == _OFF_TOPIC_REPLY
    assert "falls outside the scope of PakFin" in answer["summary"]
    assert answer["findings"] == []
    assert answer["source_references"] == []
    assert conversation_intent("give me a biryani recipe")[0] == "off_topic"


def test_typoed_off_topic_travel_request_gets_one_short_refusal() -> None:
    graph = _conversation_graph()
    question = "i wnat vesit mareey please give me the trap plan"

    assert conversation_intent(question) == ("off_topic", _OFF_TOPIC_REPLY)
    result = graph.invoke({"question": question})
    answer = result["answer"]

    assert answer["status"] == "unavailable"
    assert answer["summary"] == _OFF_TOPIC_REPLY
    assert _natural_answer(answer) == _OFF_TOPIC_REPLY
    assert "\n\n" not in _natural_answer(answer)
    assert answer["findings"] == []
    assert answer["source_references"] == []


def test_duplicate_disclaimer_is_not_repeated_in_rendered_answer() -> None:
    disclaimer = (
        "PakFin provides general financial research information, not personalized "
        "investment advice, and cannot guarantee returns."
    )
    answer = {
        "status": "unavailable",
        "summary": disclaimer,
        "findings": [],
        "unavailable_items": [disclaimer],
        "limitations": [disclaimer],
    }

    rendered = _natural_answer(answer)

    assert rendered == disclaimer
    assert rendered.count("not personalized investment advice") == 1


def test_random_entity_request_is_off_topic_but_financial_entity_is_not() -> None:
    assert conversation_intent("tell me about virat kohli")[0] == "off_topic"
    assert conversation_intent("who is leonardo dicaprio")[0] == "off_topic"
    assert is_conversation_question("tell me about HBL") is False
    assert is_conversation_question("tell me about HBL stock") is False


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
