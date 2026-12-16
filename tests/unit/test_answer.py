"""T027 contract tests for evidence-grounded financial answer formatting."""

from datetime import datetime, timezone

import pytest

from pakfin import schemas


def research_answer(**overrides: object):
    """Build the canonical answer value expected from T030."""
    finding = {
        "finding_id": "finding-fact",
        "kind": "fact",
        "claim": "ABC closed at PKR 11.75 on 2024-01-02.",
        "value": "11.75",
        "unit": "PKR/share",
        "period": "2024-01-02",
        "source_ids": ["psx:row:2"],
        "calculation_definition": None,
        "evidence_status": "verified",
    }
    source = {
        "source_id": "psx:row:2",
        "source_type": "historical_market",
        "title_or_name": "PSX historical prices",
        "source_uri_or_reference": "prices.csv:row:2:ABC:2024-01-02",
        "observation_time": datetime(2024, 1, 2, tzinfo=timezone.utc),
        "publication_date": None,
        "retrieved_at": None,
        "page_number": None,
        "section_path": None,
    }
    values: dict[str, object] = {
        "request_id": "request-1",
        "status": "complete",
        "summary": "ABC closed at PKR 11.75 on 2024-01-02.",
        "findings": [finding],
        "source_references": [source],
        "coverage": {
            "requested_period": {"start": "2024-01-02", "end": "2024-01-02"},
            "returned_period": {"start": "2024-01-02", "end": "2024-01-02"},
            "unobserved_calendar_dates": [],
            "notes": [],
        },
        "unavailable_items": [],
        "limitations": [],
        "generated_at": datetime(2024, 1, 3, 10, tzinfo=timezone.utc),
        "data_classification": "historical",
    }
    values.update(overrides)
    model = getattr(schemas, "ResearchAnswer", None)
    assert model is not None, "T030 must implement pakfin.schemas.ResearchAnswer"
    return model.model_validate(values)


def format_answer(answer) -> str:
    """Resolve the answer formatter assigned to T034."""
    from pakfin.research import answer as answer_module

    formatter = getattr(answer_module, "format_research_answer", None)
    assert callable(formatter), "T034 must expose format_research_answer(answer)"
    return formatter(answer)


def test_formatted_fact_includes_citation_source_identity_and_relevant_date() -> None:
    rendered = format_answer(research_answer())

    assert "ABC closed at PKR 11.75" in rendered
    assert "psx:row:2" in rendered
    assert "PSX historical prices" in rendered
    assert "prices.csv:row:2:ABC:2024-01-02" in rendered
    assert "2024-01-02" in rendered


def test_formatted_calculation_shows_value_unit_period_and_definition() -> None:
    calculation = {
        "finding_id": "finding-change",
        "kind": "calculation",
        "claim": "ABC's closing price increased by PKR 1.00.",
        "value": "1.00",
        "unit": "PKR/share",
        "period": {"start": "2024-01-02", "end": "2024-01-03"},
        "source_ids": ["psx:row:2", "psx:row:3"],
        "calculation_definition": (
            "close on end date minus close on start date; round to 2 decimal places"
        ),
        "evidence_status": "verified",
    }
    third_source = {
        "source_id": "psx:row:3",
        "source_type": "historical_market",
        "title_or_name": "PSX historical prices",
        "source_uri_or_reference": "prices.csv:row:3:ABC:2024-01-03",
        "observation_time": datetime(2024, 1, 3, tzinfo=timezone.utc),
        "publication_date": None,
        "retrieved_at": None,
        "page_number": None,
        "section_path": None,
    }
    answer = research_answer(
        findings=[calculation],
        source_references=[
            research_answer().source_references[0].model_dump(),
            third_source,
        ],
    )

    rendered = format_answer(answer)

    assert "PKR 1.00" in rendered
    assert "2024-01-02" in rendered and "2024-01-03" in rendered
    assert "close on end date minus close on start date" in rendered
    assert "2 decimal places" in rendered
    assert "psx:row:2" in rendered and "psx:row:3" in rendered


def test_facts_analysis_and_disclosed_assumptions_are_distinguishable() -> None:
    fact = research_answer().findings[0].model_dump()
    analysis = {
        "finding_id": "finding-analysis",
        "kind": "analysis",
        "claim": "The two observations show an increase over the stated period.",
        "value": None,
        "unit": None,
        "period": {"start": "2024-01-02", "end": "2024-01-03"},
        "source_ids": ["psx:row:2", "psx:row:3"],
        "calculation_definition": None,
        "evidence_status": "verified",
    }
    assumption = {
        "finding_id": "finding-assumption",
        "kind": "assumption",
        "claim": "Assumption: both quoted values use PKR per share.",
        "value": None,
        "unit": "PKR/share",
        "period": None,
        "source_ids": [],
        "calculation_definition": None,
        "evidence_status": "incomplete",
    }
    base = research_answer()
    second_source = {
        **base.source_references[0].model_dump(),
        "source_id": "psx:row:3",
        "source_uri_or_reference": "prices.csv:row:3:ABC:2024-01-03",
        "observation_time": datetime(2024, 1, 3, tzinfo=timezone.utc),
    }
    answer = research_answer(
        findings=[fact, analysis, assumption],
        source_references=[base.source_references[0].model_dump(), second_source],
        limitations=["Assumption: both quoted values use PKR per share."],
    )

    rendered = format_answer(answer)

    assert "Fact" in rendered
    assert "Analysis" in rendered
    assert "Assumption" in rendered
    assert "The two observations show an increase" in rendered
    assert "both quoted values use PKR per share" in rendered


def test_mixed_answer_labels_historical_and_provider_values_separately() -> None:
    historical = research_answer().findings[0].model_dump()
    live = {
        "finding_id": "finding-live",
        "kind": "fact",
        "claim": "The provider reported a current close of PKR 12.34.",
        "value": "12.34",
        "unit": "PKR/share",
        "period": "2024-01-03T09:00:00+00:00",
        "source_ids": ["provider:abc:close"],
        "calculation_definition": None,
        "evidence_status": "verified",
    }
    provider_source = {
        "source_id": "provider:abc:close",
        "source_type": "external_market",
        "title_or_name": "Fixture Market Provider",
        "source_uri_or_reference": "fixture-provider:ABC:close",
        "observation_time": datetime(2024, 1, 3, 9, tzinfo=timezone.utc),
        "publication_date": None,
        "retrieved_at": datetime(2024, 1, 3, 9, 2, tzinfo=timezone.utc),
        "page_number": None,
        "section_path": None,
    }
    base = research_answer()
    answer = research_answer(
        findings=[historical, live],
        source_references=[base.source_references[0].model_dump(), provider_source],
        data_classification="mixed",
    )

    rendered = format_answer(answer)

    assert "historical" in rendered.lower()
    assert "live" in rendered.lower() or "current" in rendered.lower()
    assert "Fixture Market Provider" in rendered
    assert "2024-01-03T09:00:00+00:00" in rendered
    assert "2024-01-03T09:02:00+00:00" in rendered


def test_unavailable_information_and_limitations_are_visible_without_fabricated_values() -> None:
    answer = research_answer(
        status="partial",
        summary="Local history is available; the requested document evidence is unavailable.",
        unavailable_items=["No matching annual report was available."],
        limitations=["The local history does not establish the requested revenue figure."],
    )

    rendered = format_answer(answer)

    assert "unavailable" in rendered.lower() or "partial" in rendered.lower()
    assert "No matching annual report was available" in rendered
    assert "does not establish the requested revenue figure" in rendered
    assert "revenue" not in " ".join(
        finding.claim for finding in answer.findings if finding.kind == "fact"
    ).lower()


def test_unverified_factual_finding_is_not_formatted_as_supported_fact() -> None:
    invalid_finding = research_answer().findings[0].model_dump()
    invalid_finding["evidence_status"] = "conflicting"
    answer = research_answer(
        summary="Sources conflict; the requested closing price could not be verified.",
        findings=[invalid_finding],
        limitations=["Sources conflict; the closing price could not be verified."],
    )

    rendered = format_answer(answer)

    assert "Sources conflict" in rendered
    assert "could not be verified" in rendered
    assert "ABC closed at PKR 11.75" not in rendered


def test_finding_cannot_cite_a_source_missing_from_validated_source_references() -> None:
    invalid_finding = research_answer().findings[0].model_dump()
    invalid_finding["source_ids"] = ["invented-citation"]
    answer = research_answer(findings=[invalid_finding])

    with pytest.raises(ValueError, match="citation|source|reference|evidence"):
        format_answer(answer)
