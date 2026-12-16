"""T024 tests for source-backed evidence validation and citation resolution.

The evidence service is implemented by T031. These tests define its contract
without adding production behavior in this test-authoring task.
"""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from pakfin import schemas


def schema(name: str):
    """Resolve the model type introduced by T030 with a focused failure."""
    value = getattr(schemas, name, None)
    assert value is not None, f"T030 must implement pakfin.schemas.{name}"
    return value


def evidence_api():
    """Resolve the T031 validator without prescribing its internal structure."""
    from pakfin.research import evidence

    validator = getattr(evidence, "validate_evidence", None)
    assert callable(validator), (
        "T031 must expose validate_evidence(answer) for the evidence contract"
    )
    return validator


def finding(
    *,
    finding_id: str = "finding-1",
    kind: str = "fact",
    source_ids: list[str] | None = None,
    evidence_status: str = "verified",
    calculation_definition: str | None = None,
    claim: str = "ABC closed at PKR 11.75 on 2024-01-02.",
) -> dict[str, object]:
    return {
        "finding_id": finding_id,
        "kind": kind,
        "claim": claim,
        "value": "11.75",
        "unit": "PKR/share",
        "period": "2024-01-02",
        "source_ids": source_ids if source_ids is not None else ["hist-1"],
        "calculation_definition": calculation_definition,
        "evidence_status": evidence_status,
    }


def source_reference(
    *,
    source_id: str = "hist-1",
    source_type: str = "historical_market",
    title_or_name: str = "PSX historical prices",
    source_uri_or_reference: str = "prices.csv:row:2:ABC:2024-01-02",
    observation_time: object = datetime(2024, 1, 2, tzinfo=timezone.utc),
    publication_date: str | None = None,
    retrieved_at: object = None,
    page_number: int | None = None,
    section_path: str | None = None,
) -> dict[str, object]:
    return {
        "source_id": source_id,
        "source_type": source_type,
        "title_or_name": title_or_name,
        "source_uri_or_reference": source_uri_or_reference,
        "observation_time": observation_time,
        "publication_date": publication_date,
        "retrieved_at": retrieved_at,
        "page_number": page_number,
        "section_path": section_path,
    }


def answer(
    *,
    findings: list[dict[str, object]] | None = None,
    sources: list[dict[str, object]] | None = None,
    limitations: list[str] | None = None,
    unavailable_items: list[str] | None = None,
) -> dict[str, object]:
    return {
        "request_id": "request-1",
        "status": "complete",
        "summary": "ABC closed at PKR 11.75 on 2024-01-02.",
        "findings": findings if findings is not None else [finding()],
        "source_references": sources if sources is not None else [source_reference()],
        "coverage": {
            "requested_period": {"start": "2024-01-02", "end": "2024-01-02"},
            "returned_period": {"start": "2024-01-02", "end": "2024-01-02"},
            "unobserved_calendar_dates": [],
            "notes": [],
        },
        "unavailable_items": unavailable_items or [],
        "limitations": limitations or [],
        "generated_at": datetime(2024, 1, 3, 10, tzinfo=timezone.utc),
        "data_classification": "historical",
    }


def make_answer(**kwargs: object):
    return schema("ResearchAnswer").model_validate(answer(**kwargs))


def test_valid_fact_resolves_to_the_matching_source_identity() -> None:
    validator = evidence_api()
    result = validator(make_answer())

    assert result.findings[0].source_ids == ["hist-1"]
    assert result.source_references[0].source_id == "hist-1"
    assert result.source_references[0].source_uri_or_reference == (
        "prices.csv:row:2:ABC:2024-01-02"
    )


def test_fact_with_unknown_or_invented_citation_id_is_rejected() -> None:
    validator = evidence_api()
    invalid = make_answer(findings=[finding(source_ids=["made-up-source"])])

    with pytest.raises(ValueError, match="source|citation|evidence"):
        validator(invalid)


def test_source_id_cannot_resolve_to_conflicting_source_identities() -> None:
    validator = evidence_api()
    conflicting_source = source_reference(
        source_uri_or_reference="different.csv:row:9:ABC:2024-01-02"
    )
    invalid = make_answer(sources=[source_reference(), conflicting_source])

    with pytest.raises(ValueError, match="conflict|duplicate|source|identity"):
        validator(invalid)


@pytest.mark.parametrize("status", ["conflicting", "incomplete", "unavailable"])
def test_unusable_evidence_status_cannot_support_a_factual_claim(status: str) -> None:
    validator = evidence_api()
    invalid = make_answer(findings=[finding(evidence_status=status)])

    with pytest.raises(ValueError, match="conflict|incomplete|unavailable|evidence"):
        validator(invalid)


def test_invalid_or_incomplete_evidence_can_be_reported_as_a_disclosed_limitation() -> None:
    validator = evidence_api()
    disclosed = make_answer(
        findings=[
            finding(
                kind="unavailable",
                source_ids=[],
                evidence_status="incomplete",
                claim="A complete observation was unavailable.",
            )
        ],
        sources=[],
        unavailable_items=["A complete observation was unavailable."],
        limitations=["The retrieved source record was incomplete."],
    )

    result = validator(disclosed)
    assert result.findings[0].kind == "unavailable"
    assert result.source_references == []
    assert result.unavailable_items
    assert result.limitations


def test_factual_finding_without_source_is_rejected_but_disclosed_assumption_is_allowed() -> None:
    validator = evidence_api()
    unsupported = make_answer(findings=[finding(source_ids=[])], sources=[])
    with pytest.raises(ValueError, match="source|citation|evidence"):
        validator(unsupported)

    disclosed_assumption = make_answer(
        findings=[
            finding(
                kind="assumption",
                source_ids=[],
                claim="Assumption: the reported value is in PKR per share.",
            )
        ],
        sources=[],
        limitations=["Assumption: the reported value is in PKR per share."],
    )
    result = validator(disclosed_assumption)
    assert result.findings[0].kind == "assumption"
    assert result.findings[0].source_ids == []
    assert result.limitations


def test_calculation_requires_definition_and_source_inputs() -> None:
    validator = evidence_api()
    calc = finding(
        kind="calculation",
        claim="ABC changed by PKR 1.00 over the period.",
        source_ids=["hist-1", "hist-2"],
        calculation_definition="closing price on end date minus closing price on start date",
    )
    sources = [
        source_reference(),
        source_reference(
            source_id="hist-2",
            source_uri_or_reference="prices.csv:row:3:ABC:2024-01-03",
            observation_time=datetime(2024, 1, 3, tzinfo=timezone.utc),
        ),
    ]
    result = validator(make_answer(findings=[calc], sources=sources))
    assert result.findings[0].kind == "calculation"
    assert result.findings[0].calculation_definition


def test_analysis_and_assumption_kinds_are_preserved_as_distinct_labels() -> None:
    validator = evidence_api()
    findings = [
        finding(finding_id="analysis-1", kind="analysis", claim="The close rose over this period."),
        finding(
            finding_id="assumption-1",
            kind="assumption",
            source_ids=[],
            claim="Assumption: the two reported prices use the same unit.",
        ),
    ]
    result = validator(
        make_answer(
            findings=findings,
            limitations=["Assumption: the two reported prices use the same unit."],
        )
    )

    assert [item.kind for item in result.findings] == ["analysis", "assumption"]


def test_external_source_requires_provider_identity_and_observation_retrieval_times() -> None:
    validator = evidence_api()
    live_finding = finding()
    live_source = source_reference(
        source_type="external_market",
        title_or_name="Fixture Market Provider",
        source_uri_or_reference="fixture-provider:ABC:close",
        observation_time=datetime(2024, 1, 3, 9, tzinfo=timezone.utc),
        retrieved_at=datetime(2024, 1, 3, 9, 2, tzinfo=timezone.utc),
    )
    valid = make_answer(
        findings=[live_finding],
        sources=[live_source],
        limitations=[],
    )
    assert validator(valid).source_references[0].title_or_name == "Fixture Market Provider"

    for missing in ("observation_time", "retrieved_at", "title_or_name"):
        values = source_reference(
            source_type="external_market",
            title_or_name="Fixture Market Provider",
            source_uri_or_reference="fixture-provider:ABC:close",
            observation_time=datetime(2024, 1, 3, 9, tzinfo=timezone.utc),
            retrieved_at=datetime(2024, 1, 3, 9, 2, tzinfo=timezone.utc),
        )
        values[missing] = None if missing != "title_or_name" else ""
        with pytest.raises(ValueError, match="provider|observation|retriev|source|metadata"):
            validator(make_answer(findings=[live_finding], sources=[values]))


def test_document_reference_allows_unknown_publication_and_location_without_invention() -> None:
    validator = evidence_api()
    document = source_reference(
        source_type="financial_document",
        title_or_name="annual-report.pdf",
        source_uri_or_reference="financial_documents/annual-report.pdf",
        observation_time=None,
        publication_date=None,
        retrieved_at=None,
        page_number=None,
        section_path=None,
    )
    result = validator(make_answer(sources=[document]))

    assert result.source_references[0].publication_date is None
    assert result.source_references[0].page_number is None
    assert result.source_references[0].section_path is None


@pytest.mark.parametrize(
    "missing_field", ["source_id", "source_type", "title_or_name", "source_uri_or_reference"]
)
def test_source_reference_missing_required_identity_metadata_is_rejected(
    missing_field: str,
) -> None:
    validator = evidence_api()
    invalid_source = source_reference()
    invalid_source[missing_field] = "" if missing_field != "source_type" else "unknown"
    with pytest.raises((ValidationError, ValueError), match="source|identity|metadata|reference"):
        validator(make_answer(sources=[invalid_source]))
