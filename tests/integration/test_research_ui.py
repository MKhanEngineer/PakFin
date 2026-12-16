"""T028 integration tests for the natural-language research UI."""

from datetime import datetime, timezone

from pakfin.ui import views


class FakeGraph:
    def __init__(self, result: dict[str, object] | Exception) -> None:
        self.result = result
        self.requests: list[dict[str, object]] = []

    def invoke(self, state: dict[str, object]) -> dict[str, object]:
        self.requests.append(state)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FakeStreamlit:
    """Capture Streamlit input and display calls without launching a browser."""

    def __init__(self, question: str, *, submit: bool = True) -> None:
        self.question = question
        self.submit = submit
        self.inputs: dict[str, object] = {}
        self.headings: list[str] = []
        self.displayed: list[str] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def text_area(self, label: str, **kwargs: object) -> str:
        self.inputs[label] = kwargs
        return self.question

    def button(self, label: str) -> bool:
        self.inputs[label] = self.submit
        return self.submit

    def markdown(self, value: object, **kwargs: object) -> None:
        self.displayed.append(str(value))

    def write(self, value: object, **kwargs: object) -> None:
        self.displayed.append(str(value))

    def caption(self, value: object) -> None:
        self.displayed.append(str(value))

    def info(self, value: object) -> None:
        self.displayed.append(str(value))

    def warning(self, value: object) -> None:
        self.displayed.append(str(value))

    def error(self, value: object) -> None:
        self.displayed.append(str(value))


def render_research_ui(ui: FakeStreamlit, graph: FakeGraph):
    renderer = getattr(views, "render_research_ui", None)
    assert callable(renderer), "T035 must expose render_research_ui(st, graph)"
    return renderer(ui, graph)


def complete_answer() -> dict[str, object]:
    return {
        "request_id": "request-1",
        "status": "complete",
        "summary": "ABC closed at PKR 11.75 on 2024-01-02.",
        "findings": [
            {
                "finding_id": "fact-1",
                "kind": "fact",
                "claim": "ABC closed at PKR 11.75 on 2024-01-02.",
                "value": "11.75",
                "unit": "PKR/share",
                "period": "2024-01-02",
                "source_ids": ["psx:row:2"],
                "calculation_definition": None,
                "evidence_status": "verified",
            },
            {
                "finding_id": "analysis-1",
                "kind": "analysis",
                "claim": "The observations show a rise over the selected period.",
                "value": None,
                "unit": None,
                "period": "2024-01-02/2024-01-03",
                "source_ids": ["psx:row:2", "psx:row:3"],
                "calculation_definition": None,
                "evidence_status": "verified",
            },
            {
                "finding_id": "assumption-1",
                "kind": "assumption",
                "claim": "Assumption: both values use PKR per share.",
                "value": None,
                "unit": "PKR/share",
                "period": None,
                "source_ids": [],
                "calculation_definition": None,
                "evidence_status": "incomplete",
            },
        ],
        "source_references": [
            {
                "source_id": "psx:row:2",
                "source_type": "historical_market",
                "title_or_name": "PSX historical prices",
                "source_uri_or_reference": "prices.csv:row:2:ABC:2024-01-02",
                "observation_time": "2024-01-02T00:00:00+00:00",
                "retrieved_at": None,
            },
            {
                "source_id": "psx:row:3",
                "source_type": "historical_market",
                "title_or_name": "PSX historical prices",
                "source_uri_or_reference": "prices.csv:row:3:ABC:2024-01-03",
                "observation_time": "2024-01-03T00:00:00+00:00",
                "retrieved_at": None,
            },
        ],
        "coverage": {
            "requested_period": {"start": "2024-01-02", "end": "2024-01-03"},
            "returned_period": {"start": "2024-01-02", "end": "2024-01-03"},
            "unobserved_calendar_dates": [],
            "notes": [],
        },
        "unavailable_items": [],
        "limitations": ["Assumption: both values use PKR per share."],
        "generated_at": datetime(2024, 1, 4, 10, tzinfo=timezone.utc),
        "data_classification": "historical",
    }


def test_natural_language_question_is_submitted_unchanged_and_answer_is_rendered() -> None:
    question = "What was ABC's closing price on 2 January 2024?"
    graph = FakeGraph({"answer": complete_answer()})
    ui = FakeStreamlit(question)

    result = render_research_ui(ui, graph)

    assert graph.requests == [{"question": question}]
    assert result["status"] == "complete"
    rendered = "\n".join(ui.displayed)
    assert "ABC closed at PKR 11.75" in rendered
    assert "complete" in rendered.lower()


def test_answer_displays_finding_types_citations_sources_and_relevant_dates() -> None:
    ui = FakeStreamlit("Summarize ABC's prices.")
    render_research_ui(ui, FakeGraph({"answer": complete_answer()}))

    rendered = "\n".join(ui.displayed)
    for expected in (
        "Fact",
        "Analysis",
        "Assumption",
        "psx:row:2",
        "PSX historical prices",
        "prices.csv:row:2:ABC:2024-01-02",
        "2024-01-02",
        "both values use PKR per share",
    ):
        assert expected.lower() in rendered.lower()


def test_unavailable_answer_displays_missing_information_and_limitations() -> None:
    answer = complete_answer()
    answer.update(
        {
            "status": "unavailable",
            "summary": "The requested report evidence is unavailable.",
            "findings": [],
            "source_references": [],
            "unavailable_items": ["No matching annual report was available."],
            "limitations": ["No document corpus is configured."],
        }
    )
    ui = FakeStreamlit("What did ABC report for revenue?")

    render_research_ui(ui, FakeGraph({"answer": answer}))

    rendered = "\n".join(ui.displayed).lower()
    assert "unavailable" in rendered
    assert "no matching annual report was available" in rendered
    assert "no document corpus is configured" in rendered


def test_clarification_status_displays_question_for_user_without_claims() -> None:
    answer = complete_answer()
    answer.update(
        {
            "status": "needs_clarification",
            "summary": "Which ABC company and reporting period do you mean?",
            "findings": [],
            "source_references": [],
            "unavailable_items": ["Company identity and period are ambiguous."],
            "limitations": ["No source query was run until the request is clarified."],
        }
    )
    ui = FakeStreamlit("Tell me about ABC revenue.")

    render_research_ui(ui, FakeGraph({"answer": answer}))

    rendered = "\n".join(ui.displayed).lower()
    assert "clarification" in rendered or "needs_clarification" in rendered
    assert "which abc company" in rendered
    assert "no source query was run" in rendered


def test_research_error_is_shown_as_a_clear_ui_message() -> None:
    ui = FakeStreamlit("What happened to ABC?")

    render_research_ui(ui, FakeGraph(RuntimeError("research workflow unavailable")))

    assert any("research" in message.lower() and "unavailable" in message.lower() for message in ui.displayed)


def test_missing_research_graph_message_does_not_claim_api_key_is_invalid() -> None:
    ui = FakeStreamlit("What happened to ABC?")

    render_research_ui(ui, None)

    message = " ".join(ui.displayed).lower()
    assert "pakfin_chat_model_provider" in message
    assert "pakfin_chat_model" in message
    assert "pakfin_llm_api_key" in message
    assert "checked when a research request is sent" in message
    assert "invalid" not in message


def test_empty_question_does_not_submit_graph_request() -> None:
    graph = FakeGraph({"answer": complete_answer()})
    ui = FakeStreamlit("   ")

    render_research_ui(ui, graph)

    assert graph.requests == []
    assert any("question" in message.lower() for message in ui.displayed)


def test_unverified_findings_are_not_presented_as_supported_facts() -> None:
    answer = complete_answer()
    answer["findings"] = [
        {
            "finding_id": "unverified-1",
            "kind": "fact",
            "claim": "ABC definitely earned PKR 10 billion.",
            "value": "10000000000",
            "unit": "PKR",
            "period": "2024",
            "source_ids": [],
            "calculation_definition": None,
            "evidence_status": "incomplete",
        }
    ]
    answer["source_references"] = []
    answer["summary"] = "The revenue claim could not be verified."
    answer["unavailable_items"] = ["Verified revenue evidence is unavailable."]
    answer["limitations"] = ["The reported revenue claim is unverified."]
    ui = FakeStreamlit("What was ABC revenue?")

    render_research_ui(ui, FakeGraph({"answer": answer}))

    rendered = "\n".join(ui.displayed).lower()
    assert "could not be verified" in rendered or "unverified" in rendered
    assert "definitely earned pkr 10 billion" not in rendered
