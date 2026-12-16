"""Evidence validation and citation resolution for research answers."""

from __future__ import annotations

from collections.abc import Mapping

from pakfin.schemas import (
    EvidenceStatus,
    FindingKind,
    ResearchAnswer,
    ResearchFinding,
    SourceReference,
    SourceType,
)


def validate_evidence(answer: ResearchAnswer | Mapping[str, object]) -> ResearchAnswer:
    """Validate that answer findings are supported by its declared sources.

    Returns the validated immutable answer. Invalid source identities, citations,
    evidence statuses, or undisclosed limitations raise ``ValueError``.
    """
    if not isinstance(answer, ResearchAnswer):
        answer = ResearchAnswer.model_validate(answer)

    sources: dict[str, SourceReference] = {}
    for source in answer.source_references:
        previous = sources.get(source.source_id)
        if previous is not None and previous != source:
            raise ValueError(
                f"conflicting source identity for citation ID {source.source_id!r}"
            )
        sources[source.source_id] = source

    for finding in answer.findings:
        _validate_finding(finding, sources, answer)

    return answer


def _validate_finding(
    finding: ResearchFinding,
    sources: Mapping[str, SourceReference],
    answer: ResearchAnswer,
) -> None:
    disclosures = _disclosures(answer)
    is_disclosed_limitation = (
        finding.claim in disclosures
        or any(finding.claim in item for item in disclosures)
        or any(item in finding.claim for item in disclosures)
    )

    resolved: list[SourceReference] = []
    for source_id in finding.source_ids:
        source = sources.get(source_id)
        if source is None:
            raise ValueError(
                f"finding {finding.finding_id!r} cites unknown source/citation {source_id!r}"
            )
        resolved.append(source)

    if finding.kind is FindingKind.UNAVAILABLE:
        if not is_disclosed_limitation:
            raise ValueError(
                f"unavailable finding {finding.finding_id!r} must be disclosed as a limitation"
            )
        return

    if finding.kind is FindingKind.ASSUMPTION:
        if not finding.source_ids and not (
            finding.claim.lower().startswith("assumption:") and is_disclosed_limitation
        ):
            raise ValueError("source-free assumptions must be explicitly disclosed")
        if finding.evidence_status is not EvidenceStatus.VERIFIED and not is_disclosed_limitation:
            raise ValueError("unverified assumptions must be disclosed as a limitation")
        return

    if not resolved:
        raise ValueError(
            f"factual or analytical finding {finding.finding_id!r} has no valid source evidence"
        )

    if finding.evidence_status is not EvidenceStatus.VERIFIED:
        raise ValueError(
            f"finding {finding.finding_id!r} has {finding.evidence_status.value} evidence"
        )

    if finding.kind is FindingKind.CALCULATION:
        if not finding.calculation_definition:
            raise ValueError("calculation finding requires a definition")
        if finding.value is None or not finding.unit or finding.period is None:
            raise ValueError("calculation finding requires value, unit, and period inputs")

    for source in resolved:
        _validate_source_provenance(source)


def _validate_source_provenance(source: SourceReference) -> None:
    if not source.source_id.strip() or not source.title_or_name.strip():
        raise ValueError("source identity metadata must not be empty")
    if not source.source_uri_or_reference.strip():
        raise ValueError("source reference metadata must not be empty")
    if source.source_type is SourceType.EXTERNAL_MARKET:
        if source.observation_time is None:
            raise ValueError("external provider source requires observation time")
        if source.retrieved_at is None:
            raise ValueError("external provider source requires retrieval timestamp")


def _disclosures(answer: ResearchAnswer) -> tuple[str, ...]:
    return tuple(
        text
        for text in (*answer.unavailable_items, *answer.limitations)
        if text.strip()
    )
