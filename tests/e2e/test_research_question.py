"""T029 end-to-end tests for a fixture-backed, evidence-grounded research flow."""

from datetime import datetime, timezone
from pathlib import Path

from pakfin.data.csv_loader import load_historical_dataset
from pakfin.providers.financial_data import ExternalMarketResult, ExternalMarketStatus
from pakfin.ui import views


FIXTURE = Path(__file__).parents[1] / "fixtures" / "psx_prices_valid.csv"


def build_tools(dataset, *, document_retriever, provider=None):
    from pakfin.tools import research_tools

    builder = getattr(research_tools, "build_research_tools", None)
    assert callable(builder), "T032 must expose build_research_tools(...)"
    return {
        tool.name: tool
        for tool in builder(
            dataset,
            document_retriever=document_retriever,
            provider=provider,
        )
    }


def build_graph(*, interpreter, tools, evidence_validator, answer_generator):
    from pakfin.research import graph

    builder = getattr(graph, "build_research_graph", None)
    assert callable(builder), "T033 must expose build_research_graph(...)"
    return builder(
        interpreter=interpreter,
        tools=tools,
        evidence_validator=evidence_validator,
        answer_generator=answer_generator,
    )


def render_research_ui(ui, graph):
    renderer = getattr(views, "render_research_ui", None)
    assert callable(renderer), "T035 must expose render_research_ui(st, graph)"
    return renderer(ui, graph)


class FakeInterpreter:
    def __init__(
        self,
        requirements: list[str],
        *,
        ambiguous: bool = False,
        date_range: dict[str, str] | None = None,
    ) -> None:
        self.requirements = requirements
        self.ambiguous = ambiguous
        self.date_range = date_range or {"start": "2024-01-02", "end": "2024-01-02"}
        self.questions: list[str] = []

    def __call__(self, question: str) -> dict[str, object]:
        self.questions.append(question)
        return {
            "request_id": "e2e-request-1",
            "intent": "research",
            "symbols": ["ABC"],
            "date_range": self.date_range,
            "source_requirements": self.requirements,
            "needs_clarification": self.ambiguous,
            "clarification": "Which company or period do you mean?" if self.ambiguous else None,
        }


class FakeDocumentRetriever:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict[str, object]] = []

    def search(self, *, question: str, symbols=None, date_range=None):
        self.calls.append({"question": question, "symbols": symbols, "date_range": date_range})
        if self.fail:
            raise RuntimeError("document backend secret detail")
        return [
            {
                "chunk_id": "annual-report:p4:chunk-1",
                "document_id": "annual-report",
                "text": "Revenue was reported for the year ended 2023-12-31.",
                "page_number": 4,
                "section_path": "Operating Results/Revenue",
                "source_id": "annual-report:p4",
                "source_type": "financial_document",
                "title_or_name": "ABC Annual Report 2023",
                "source_uri_or_reference": "financial_documents/abc-2023.pdf",
                "publication_date": "2024-03-15",
            }
        ]


class FakeProvider:
    provider_id = "fixture-provider"

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.requests = []

    def fetch(self, request):
        self.requests.append(request)
        if self.fail:
            raise RuntimeError("provider secret detail")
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


class FakeEvidenceValidator:
    def __init__(self) -> None:
        self.candidates: list[dict[str, object]] = []

    def __call__(self, candidate: dict[str, object]) -> dict[str, object]:
        self.candidates.append(candidate)
        findings = candidate.get("findings", [])
        sources = candidate.get("source_references", [])
        source_ids = {source["source_id"] for source in sources}
        for finding in findings:
            if any(source_id not in source_ids for source_id in finding["source_ids"]):
                raise ValueError("finding cites a source outside validated evidence")
            if finding["kind"] in {"fact", "calculation"} and not finding["source_ids"]:
                raise ValueError("factual finding has no validated source")
        return {**candidate, "findings": findings, "source_references": sources}


class FakeAnswerModel:
    """Compose only from the evidence passed to answer generation."""

    def __init__(
        self, *, invent_claim: bool = False, include_calculation: bool = False
    ) -> None:
        self.invent_claim = invent_claim
        self.include_calculation = include_calculation
        self.inputs: list[dict[str, object]] = []

    def __call__(self, validated: dict[str, object]) -> dict[str, object]:
        self.inputs.append(validated)
        findings = list(validated.get("findings", []))
        sources = list(validated.get("source_references", []))
        source_types = {source.get("source_type") for source in sources}
        if {"historical_market", "financial_document"}.issubset(source_types):
            evidence_ids = [source["source_id"] for source in sources]
            findings.extend(
                [
                    {
                        "finding_id": "e2e-analysis",
                        "kind": "analysis",
                        "claim": "Market observations and reported document facts are distinct evidence types.",
                        "value": None,
                        "unit": None,
                        "period": None,
                        "source_ids": evidence_ids,
                        "calculation_definition": None,
                        "evidence_status": "verified",
                    },
                    {
                        "finding_id": "e2e-assumption",
                        "kind": "assumption",
                        "claim": "Assumption: the report period refers to fiscal year 2023.",
                        "value": None,
                        "unit": None,
                        "period": None,
                        "source_ids": [],
                        "calculation_definition": None,
                        "evidence_status": "incomplete",
                    },
                ]
            )
        if self.include_calculation:
            historical_ids = [
                source["source_id"]
                for source in sources
                if source.get("source_type") == "historical_market"
            ]
            if len(historical_ids) >= 2:
                # Precomputed from the fixture's 11.75 and 0.00 close values;
                # the fake language model does not perform the arithmetic.
                findings.append(
                    {
                        "finding_id": "e2e-calculation",
                        "kind": "calculation",
                        "claim": "ABC's closing price change over the fixture period was -11.75 PKR/share.",
                        "value": "-11.75",
                        "unit": "PKR/share",
                        "period": "2024-01-02/2024-01-04",
                        "source_ids": historical_ids[:2],
                        "calculation_definition": "close on 2024-01-04 minus close on 2024-01-02; round to 2 decimal places",
                        "evidence_status": "verified",
                    }
                )
        if self.invent_claim:
            findings.append(
                {
                    "finding_id": "invented-fact",
                    "kind": "fact",
                    "claim": "ABC definitely earned PKR 99 billion.",
                    "value": "99000000000",
                    "unit": "PKR",
                    "period": "2024",
                    "source_ids": ["invented-citation"],
                    "calculation_definition": None,
                    "evidence_status": "verified",
                }
            )
        return {
            "request_id": validated["request_id"],
            "status": validated.get("status", "complete"),
            "summary": "Answer based on the collected research evidence.",
            "findings": findings,
            "source_references": sources,
            "coverage": validated.get("coverage", {}),
            "unavailable_items": validated.get("unavailable_items", []),
            "limitations": list(validated.get("limitations", []))
            + (["Assumption: the report period refers to fiscal year 2023."] if {"historical_market", "financial_document"}.issubset(source_types) else []),
            "generated_at": datetime(2024, 1, 4, 10, tzinfo=timezone.utc),
            "data_classification": validated.get("data_classification", "historical"),
        }


class FakeStreamlit:
    def __init__(self, question: str) -> None:
        self.question = question
        self.displayed: list[str] = []

    def title(self, value: str) -> None:
        self.displayed.append(value)

    def subheader(self, value: str) -> None:
        self.displayed.append(value)

    def text_area(self, label: str, **kwargs: object) -> str:
        return self.question

    def button(self, label: str) -> bool:
        return True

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


def research_app(
    question: str,
    *,
    source_requirements: list[str],
    document_retriever: FakeDocumentRetriever | None = None,
    provider: FakeProvider | None = None,
    invent_claim: bool = False,
    include_calculation: bool = False,
    date_range: dict[str, str] | None = None,
):
    dataset = load_historical_dataset(FIXTURE)
    retriever = document_retriever or FakeDocumentRetriever()
    tools = build_tools(dataset, document_retriever=retriever, provider=provider)
    interpreter = FakeInterpreter(source_requirements, date_range=date_range)
    validator = FakeEvidenceValidator()
    model = FakeAnswerModel(
        invent_claim=invent_claim, include_calculation=include_calculation
    )
    graph = build_graph(
        interpreter=interpreter,
        tools=tools,
        evidence_validator=validator,
        answer_generator=model,
    )
    ui = FakeStreamlit(question)
    return render_research_ui(ui, graph), ui, interpreter, tools, retriever, provider, validator, model


def test_e2e_natural_language_price_question_returns_fixture_source_and_date() -> None:
    question = "What was ABC's closing price on 2 January 2024?"

    result, ui, interpreter, tools, _, _, validator, model = research_app(
        question, source_requirements=["historical_market"]
    )

    assert interpreter.questions == [question]
    assert len(tools["historical_price_lookup"].calls) == 1
    assert tools["financial_document_search"].calls == []
    assert len(validator.candidates) >= 1
    assert model.inputs
    assert result["findings"]
    fact = result["findings"][0]
    assert fact["value"] == "11.75"
    assert fact["source_ids"]
    assert result["source_references"][0]["source_id"] == fact["source_ids"][0]
    rendered = "\n".join(ui.displayed)
    assert "2024-01-02" in rendered
    assert "psx_prices_valid.csv:row:2:ABC:2024-01-02" in rendered


def test_e2e_mixed_question_collects_historical_and_document_evidence() -> None:
    question = "Compare ABC's 2 January price with the revenue discussion in its annual report."
    retriever = FakeDocumentRetriever()

    result, ui, _, tools, retriever, _, validator, model = research_app(
        question,
        source_requirements=["historical_market", "financial_document"],
        document_retriever=retriever,
    )

    assert len(tools["historical_price_lookup"].calls) == 1
    assert len(tools["financial_document_search"].calls) == 1
    assert retriever.calls[0]["question"] == question
    findings = result["findings"]
    sources = result["source_references"]
    assert {source["source_type"] for source in sources} == {
        "historical_market",
        "financial_document",
    }
    assert all(
        source_id in {source["source_id"] for source in sources}
        for finding in findings
        for source_id in finding["source_ids"]
    )
    assert validator.candidates
    assert model.inputs
    rendered = "\n".join(ui.displayed)
    assert "PSX historical prices" in rendered
    assert "ABC Annual Report 2023" in rendered
    assert "annual-report:p4" in rendered
    assert "Fact" in rendered
    assert "Analysis" in rendered
    assert "Assumption" in rendered


def test_e2e_optional_provider_failure_keeps_local_data_and_discloses_limitation() -> None:
    question = "What is ABC's current price, and what does local history show?"
    provider = FakeProvider(fail=True)

    result, ui, _, tools, _, _, _, _ = research_app(
        question,
        source_requirements=["historical_market", "external_market"],
        provider=provider,
    )

    assert len(tools["historical_price_lookup"].calls) == 1
    assert len(tools["external_market_lookup"].calls) == 1
    assert result["status"] == "partial"
    assert result["findings"]
    assert result["unavailable_items"]
    rendered = "\n".join(ui.displayed).lower()
    assert "unavailable" in rendered or "partial" in rendered
    assert "provider secret detail" not in rendered


def test_e2e_calculation_is_displayed_with_definition_period_and_sources() -> None:
    question = "Calculate ABC's closing price change from 2 January through 4 January 2024."

    result, ui, _, _, _, _, _, _ = research_app(
        question,
        source_requirements=["historical_market"],
        date_range={"start": "2024-01-02", "end": "2024-01-04"},
        include_calculation=True,
    )

    calculations = [item for item in result["findings"] if item["kind"] == "calculation"]
    assert len(calculations) == 1
    assert calculations[0]["value"] == "-11.75"
    assert len(calculations[0]["source_ids"]) == 2
    rendered = "\n".join(ui.displayed)
    assert "-11.75 PKR/share" in rendered
    assert "close on 2024-01-04 minus close on 2024-01-02" in rendered
    assert "2024-01-02/2024-01-04" in rendered


def test_e2e_missing_document_evidence_is_disclosed_without_unsupported_number() -> None:
    question = "What was ABC's reported revenue in its annual report?"
    retriever = FakeDocumentRetriever(fail=True)

    result, ui, _, tools, _, _, _, _ = research_app(
        question,
        source_requirements=["financial_document"],
        document_retriever=retriever,
    )

    assert len(tools["financial_document_search"].calls) == 1
    assert result["status"] == "unavailable"
    assert result["unavailable_items"]
    assert not any(
        finding["kind"] == "fact" and finding.get("value") is not None
        for finding in result["findings"]
    )
    rendered = "\n".join(ui.displayed).lower()
    assert "unavailable" in rendered
    assert "revenue" in rendered
    assert "document backend secret detail" not in rendered


def test_e2e_unsupported_model_number_or_invented_citation_is_not_displayed() -> None:
    question = "What was ABC's price?"

    result, ui, _, _, _, _, validator, _ = research_app(
        question,
        source_requirements=["historical_market"],
        invent_claim=True,
    )

    rendered = "\n".join(ui.displayed)
    assert "PKR 99 billion" not in rendered
    assert "invented-citation" not in rendered
    assert result["status"] in {"partial", "unavailable"}
    assert validator.candidates
