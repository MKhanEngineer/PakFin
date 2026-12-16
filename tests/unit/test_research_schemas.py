"""Contract tests for the US2 request, finding, and answer schemas.

These tests intentionally precede the US2 schema implementation (T030).
"""

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from pakfin import schemas


def schema(name: str):
    """Resolve the planned schema type with a useful failure until T030."""
    value = getattr(schemas, name, None)
    assert value is not None, f"T030 must implement pakfin.schemas.{name}"
    return value


def request_values(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "request_id": "request-1",
        "question": "What was ABC's closing price on 2024-01-02?",
        "intent": "historical_prices",
        "symbols": ["ABC"],
        "date_range": {"start": "2024-01-02", "end": "2024-01-02"},
        "metrics": ["close"],
        "include_live_data": False,
        "requested_at": datetime.fromisoformat("2024-01-03T15:00:00+05:00"),
    }
    values.update(overrides)
    return values


def finding_values(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "finding_id": "finding-1",
        "kind": "fact",
        "claim": "ABC closed at PKR 11.75 on 2024-01-02.",
        "value": "11.75",
        "unit": "PKR/share",
        "period": "2024-01-02",
        "source_ids": ["prices.csv:row:2:ABC:2024-01-02"],
        "calculation_definition": None,
        "evidence_status": "verified",
    }
    values.update(overrides)
    if overrides.get("kind") == "calculation" and "calculation_definition" not in overrides:
        values["calculation_definition"] = "close on end date minus close on start date"
    return values


def source_reference_values(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "source_id": "prices.csv:row:2:ABC:2024-01-02",
        "source_type": "historical_market",
        "title_or_name": "PSX historical prices",
        "source_uri_or_reference": "prices.csv:row:2:ABC:2024-01-02",
        "observation_time": datetime(2024, 1, 2, tzinfo=timezone.utc),
        "publication_date": None,
        "retrieved_at": None,
        "page_number": None,
        "section_path": None,
    }
    values.update(overrides)
    return values


def answer_values(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "request_id": "request-1",
        "status": "complete",
        "summary": "ABC closed at PKR 11.75 on 2024-01-02.",
        "findings": [finding_values()],
        "source_references": [source_reference_values()],
        "coverage": {
            "requested_period": {"start": "2024-01-02", "end": "2024-01-02"},
            "returned_period": {"start": "2024-01-02", "end": "2024-01-02"},
            "unobserved_calendar_dates": [],
            "notes": ["One local observation returned."],
        },
        "unavailable_items": [],
        "limitations": [],
        "generated_at": datetime.fromisoformat("2024-01-03T15:05:00+05:00"),
        "data_classification": "historical",
    }
    values.update(overrides)
    return values


def test_research_request_accepts_canonical_fields_and_normalizes_period() -> None:
    request = schema("ResearchRequest").model_validate(request_values())

    assert request.request_id == "request-1"
    assert request.question == "What was ABC's closing price on 2024-01-02?"
    assert request.intent == "historical_prices"
    assert request.symbols == ["ABC"]
    assert request.date_range.start == date(2024, 1, 2)
    assert request.date_range.end == date(2024, 1, 2)
    assert request.metrics == ["close"]
    assert request.include_live_data is False
    assert request.requested_at == datetime(2024, 1, 3, 10, tzinfo=timezone.utc)


@pytest.mark.parametrize("field", ["request_id", "question", "intent", "requested_at"])
def test_research_request_requires_canonical_required_fields(field: str) -> None:
    values = request_values()
    values.pop(field)

    with pytest.raises(ValidationError):
        schema("ResearchRequest").model_validate(values)


@pytest.mark.parametrize("intent", ["research", "historical_prices", "comparison", "report"])
def test_research_request_accepts_supported_intents(intent: str) -> None:
    request = schema("ResearchRequest").model_validate(request_values(intent=intent))
    assert request.intent == intent


def test_research_request_rejects_unknown_intent_and_reversed_dates() -> None:
    model = schema("ResearchRequest")
    with pytest.raises(ValidationError):
        model.model_validate(request_values(intent="trading_signal"))
    with pytest.raises(ValidationError):
        model.model_validate(
            request_values(date_range={"start": "2024-01-03", "end": "2024-01-02"})
        )


def test_research_request_rejects_naive_requested_timestamp() -> None:
    with pytest.raises(ValidationError):
        schema("ResearchRequest").model_validate(
            request_values(requested_at=datetime(2024, 1, 3, 10))
        )


def test_research_finding_accepts_canonical_fields_and_evidence() -> None:
    finding = schema("ResearchFinding").model_validate(finding_values())

    assert finding.finding_id == "finding-1"
    assert finding.kind == "fact"
    assert finding.source_ids == ["prices.csv:row:2:ABC:2024-01-02"]
    assert finding.evidence_status == "verified"

    ranged = schema("ResearchFinding").model_validate(
        finding_values(period={"start": "2024-01-01", "end": "2024-01-02"})
    )
    assert ranged.period.start == date(2024, 1, 1)
    assert ranged.period.end == date(2024, 1, 2)


@pytest.mark.parametrize("kind", ["fact", "calculation", "analysis", "assumption", "unavailable"])
def test_research_finding_accepts_supported_kinds(kind: str) -> None:
    finding = schema("ResearchFinding").model_validate(finding_values(kind=kind))
    assert finding.kind == kind


@pytest.mark.parametrize("status", ["verified", "conflicting", "incomplete", "unavailable"])
def test_research_finding_accepts_supported_evidence_statuses(status: str) -> None:
    finding = schema("ResearchFinding").model_validate(
        finding_values(evidence_status=status)
    )
    assert finding.evidence_status == status


def test_research_finding_requires_claim_identity_and_source_ids() -> None:
    model = schema("ResearchFinding")
    for field in ("finding_id", "kind", "claim", "source_ids", "evidence_status"):
        values = finding_values()
        values.pop(field)
        with pytest.raises(ValidationError):
            model.model_validate(values)


def test_research_finding_rejects_unknown_enums_and_requires_calculation_basis() -> None:
    model = schema("ResearchFinding")
    with pytest.raises(ValidationError):
        model.model_validate(finding_values(kind="prediction"))
    with pytest.raises(ValidationError):
        model.model_validate(finding_values(evidence_status="trusted"))
    with pytest.raises(ValidationError):
        model.model_validate(
            finding_values(kind="calculation", calculation_definition=None)
        )


def test_source_reference_validates_identity_type_and_timestamp_awareness() -> None:
    source_type = schema("SourceReference")
    reference = source_type.model_validate(source_reference_values())
    assert reference.source_type == "historical_market"
    assert reference.source_id == "prices.csv:row:2:ABC:2024-01-02"

    with pytest.raises(ValidationError):
        source_type.model_validate(source_reference_values(source_type="web_page"))
    with pytest.raises(ValidationError):
        source_type.model_validate(
            source_reference_values(retrieved_at=datetime(2024, 1, 3, 10))
        )
    with pytest.raises(ValidationError):
        source_type.model_validate(
            source_reference_values(observation_time=datetime(2024, 1, 2, 10))
        )
    with pytest.raises(ValidationError):
        source_type.model_validate(source_reference_values(page_number=0))


def test_research_answer_accepts_canonical_fields_and_nested_coverage() -> None:
    answer = schema("ResearchAnswer").model_validate(answer_values())

    assert answer.request_id == "request-1"
    assert answer.status == "complete"
    assert answer.findings[0].finding_id == "finding-1"
    assert answer.source_references[0].source_id == "prices.csv:row:2:ABC:2024-01-02"
    assert answer.coverage.requested_period.start == date(2024, 1, 2)
    assert answer.coverage.unobserved_calendar_dates == []
    assert answer.generated_at == datetime(2024, 1, 3, 10, 5, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "status", ["complete", "partial", "needs_clarification", "unavailable"]
)
def test_research_answer_accepts_supported_statuses(status: str) -> None:
    answer = schema("ResearchAnswer").model_validate(answer_values(status=status))
    assert answer.status == status


@pytest.mark.parametrize("classification", ["historical", "live", "mixed"])
def test_research_answer_accepts_data_classifications(classification: str) -> None:
    answer = schema("ResearchAnswer").model_validate(
        answer_values(data_classification=classification)
    )
    assert answer.data_classification == classification


def test_research_answer_rejects_invalid_enums_and_naive_generated_timestamp() -> None:
    model = schema("ResearchAnswer")
    with pytest.raises(ValidationError):
        model.model_validate(answer_values(status="done"))
    with pytest.raises(ValidationError):
        model.model_validate(answer_values(data_classification="mixed_up"))
    with pytest.raises(ValidationError):
        model.model_validate(
            answer_values(generated_at=datetime(2024, 1, 3, 10, 5))
        )


def test_research_answer_requires_response_fields_and_rejects_extra_fields() -> None:
    model = schema("ResearchAnswer")
    for field in (
        "request_id",
        "status",
        "summary",
        "findings",
        "source_references",
        "coverage",
        "unavailable_items",
        "limitations",
        "generated_at",
        "data_classification",
    ):
        values = answer_values()
        values.pop(field)
        with pytest.raises(ValidationError):
            model.model_validate(values)

    with pytest.raises(ValidationError):
        model.model_validate(answer_values(unexpected="not in contract"))
