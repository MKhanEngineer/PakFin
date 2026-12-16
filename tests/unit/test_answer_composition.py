"""Tests for evidence-aware model synthesis in the existing answer handoff."""

from streamlit_app import _compose_answer_from_validated_evidence
from pakfin.research.answer import format_research_answer, prepare_answer_for_display


class FakeSynthesizer:
    def __init__(self, response: dict[str, object] | Exception) -> None:
        self.response = response
        self.prompts: list[str] = []

    def invoke(self, prompt: str) -> dict[str, object]:
        self.prompts.append(prompt)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def validated_evidence() -> dict[str, object]:
    sources = [
        {
            "source_id": source_id,
            "source_type": "historical_market",
            "title_or_name": "PSX historical prices",
            "source_uri_or_reference": f"prices.csv:{source_id}",
            "observation_time": observed,
            "publication_date": None,
            "retrieved_at": None,
            "page_number": None,
            "section_path": None,
        }
        for source_id, observed in (
            ("psx:row:2", "2024-01-02"),
            ("psx:row:3", "2024-01-03"),
        )
    ]
    return {
        "request_id": "req-1",
        "status": "complete",
        "summary": "Original summary",
        "findings": [
            {
                "finding_id": "fact-1",
                "kind": "fact",
                "claim": "MEBL closed at 100.0 on 2024-01-02.",
                "value": "100.0",
                "unit": "PKR/share",
                "period": "2024-01-02",
                "source_ids": ["psx:row:2"],
                "calculation_definition": None,
                "evidence_status": "verified",
            },
            {
                "finding_id": "fact-2",
                "kind": "fact",
                "claim": "MEBL closed at 105.0 on 2024-01-03.",
                "value": "105.0",
                "unit": "PKR/share",
                "period": "2024-01-03",
                "source_ids": ["psx:row:3"],
                "calculation_definition": None,
                "evidence_status": "verified",
            },
        ],
        "source_references": sources,
        "coverage": {
            "requested_period": {"start": "2024-01-02", "end": "2024-01-03"},
            "returned_period": {"start": "2024-01-02", "end": "2024-01-03"},
            "unobserved_calendar_dates": [],
            "notes": [],
        },
        "unavailable_items": [],
        "limitations": ["This is historical data only."],
        "generated_at": "2024-01-04T00:00:00+00:00",
        "data_classification": "historical",
    }


def test_answer_synthesis_receives_validated_evidence_and_filters_bad_claims() -> None:
    synthesizer = FakeSynthesizer(
        {
            "summary": "The supplied observations cover two consecutive dates.",
            "analysis": [
                {
                    "claim": "MEBL's close rose across the supplied observations.",
                    "source_ids": ["psx:row:2", "psx:row:3"],
                },
                {
                    "claim": "MEBL reached 999 PKR.",
                    "source_ids": ["psx:row:2", "psx:row:3"],
                },
                {
                    "claim": "MEBL fell over the period.",
                    "source_ids": ["invented:row"],
                },
            ],
        }
    )

    answer = _compose_answer_from_validated_evidence(
        validated_evidence(), synthesizer=synthesizer
    )

    assert len(synthesizer.prompts) == 1
    assert "MEBL closed at 100.0" in synthesizer.prompts[0]
    assert "psx:row:3" in synthesizer.prompts[0]
    analysis = [finding for finding in answer["findings"] if finding["kind"] == "analysis"]
    assert len(analysis) == 1
    assert analysis[0]["source_ids"] == ["psx:row:2", "psx:row:3"]

    rendered = format_research_answer(prepare_answer_for_display(answer))
    assert "## Facts" in rendered
    assert "## Analysis" in rendered
    assert "## Coverage" in rendered
    assert "## Sources" in rendered
    assert "## Limitations" in rendered
    assert "999 PKR" not in rendered


def test_synthesis_failure_keeps_validated_facts_and_discloses_analysis_failure() -> None:
    answer = _compose_answer_from_validated_evidence(
        validated_evidence(),
        synthesizer=FakeSynthesizer(RuntimeError("private model error")),
    )

    assert answer["status"] == "partial"
    assert len(answer["findings"]) == 2
    assert "private model error" not in str(answer)
    rendered = format_research_answer(prepare_answer_for_display(answer))
    assert "Validated historical facts are available" in rendered
    assert "synthesis failed" in rendered
