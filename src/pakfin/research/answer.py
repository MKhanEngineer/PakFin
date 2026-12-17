"""Safe, evidence-grounded rendering for structured research answers."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from pakfin.research.evidence import validate_evidence
from pakfin.schemas import (
    FindingKind,
    ResearchAnswer,
    ResearchAnswerStatus,
    ResearchFinding,
    SourceReference,
)

_LIVE_METRIC_LABELS = {
    "live:latest_close": "Latest close",
    "live:previous_close": "Previous close",
    "live:daily_change": "Daily change",
    "live:sma20": "SMA20",
    "live:sma50": "SMA50",
    "live:rsi14": "RSI14",
    "live:support30": "30-day support",
    "live:resistance30": "30-day resistance",
    "live:signal": "Trend / signal",
}


def prepare_answer_for_display(
    answer: ResearchAnswer | Mapping[str, Any],
) -> ResearchAnswer:
    """Remove findings that fail evidence validation and disclose omissions.

    This is the UI-safe policy for model-produced candidates: valid findings can
    still be shown when another generated finding has a bad citation or status.
    ``format_research_answer`` remains strict for direct callers.
    """
    if not isinstance(answer, ResearchAnswer):
        answer = ResearchAnswer.model_validate(answer)

    grouped: dict[str, list[SourceReference]] = {}
    for source in answer.source_references:
        grouped.setdefault(source.source_id, []).append(source)
    conflicting_ids = {
        source_id
        for source_id, references in grouped.items()
        if any(reference != references[0] for reference in references[1:])
    }
    valid_sources = [
        references[0]
        for source_id, references in grouped.items()
        if source_id not in conflicting_ids
    ]
    known_ids = {source.source_id for source in valid_sources}
    base = answer.model_copy(update={"source_references": valid_sources})

    accepted: list[ResearchFinding] = []
    omitted: list[str] = []
    for finding in answer.findings:
        if any(source_id not in known_ids for source_id in finding.source_ids):
            omitted.append(
                f"Finding {finding.finding_id} was withheld because its citation "
                "could not be resolved to a unique source."
            )
            continue
        try:
            validate_evidence(base.model_copy(update={"findings": [finding]}))
        except (ValueError, TypeError):
            omitted.append(
                f"Finding {finding.finding_id} was withheld because its evidence "
                "did not pass validation."
            )
            continue
        accepted.append(finding)

    if omitted:
        status = (
            ResearchAnswerStatus.PARTIAL
            if accepted
            else ResearchAnswerStatus.UNAVAILABLE
            if answer.status.value != "needs_clarification"
            else ResearchAnswerStatus.NEEDS_CLARIFICATION
        )
        disclosures = [
            *answer.unavailable_items,
            "One or more generated claims were omitted because their evidence could not be validated.",
        ]
        limitations = [*answer.limitations, *omitted]
        summary = answer.summary if accepted else (
            answer.summary
            if status is ResearchAnswerStatus.NEEDS_CLARIFICATION
            else "No fully validated findings are available for this request."
        )
        return base.model_copy(
            update={
                "findings": accepted,
                "status": status,
                "summary": summary,
                "unavailable_items": list(dict.fromkeys(disclosures)),
                "limitations": list(dict.fromkeys(limitations)),
            }
        )
    return base


def format_research_answer(answer: ResearchAnswer | Mapping[str, Any]) -> str:
    """Render a ResearchAnswer with explicit labels, dates, and resolved sources.

    A citation that does not exist in the answer's source references invalidates
    the response. Unsupported or non-verified findings are withheld and reported
    as limitations instead of being rendered as facts.
    """
    if not isinstance(answer, ResearchAnswer):
        answer = ResearchAnswer.model_validate(answer)

    sources_by_id = {source.source_id: source for source in answer.source_references}
    for finding in answer.findings:
        for source_id in finding.source_ids:
            if source_id not in sources_by_id:
                raise ValueError(
                    f"finding {finding.finding_id!r} cites unknown source/citation {source_id!r}"
                )

    display_findings: list[ResearchFinding] = []
    omitted: list[str] = []
    for finding in answer.findings:
        if finding.evidence_status.value != "verified" and finding.kind not in (
            FindingKind.ASSUMPTION,
            FindingKind.UNAVAILABLE,
        ):
            omitted.append(
                f"Finding {finding.finding_id} was withheld because its evidence is "
                f"{finding.evidence_status.value}."
            )
            continue
        display_findings.append(finding)

    display_answer = answer.model_copy(update={"findings": display_findings})
    validated = validate_evidence(display_answer)
    verified_text = " ".join(
        f"{finding.claim} {finding.value or ''} {finding.calculation_definition or ''}"
        for finding in validated.findings
    )
    summary = validated.summary
    unsupported_summary = _numeric_tokens(summary) - _numeric_tokens(verified_text)
    if unsupported_summary:
        summary = "The requested answer contains information that could not be verified."
        omitted.append("The summary was withheld because it contained unsupported values.")

    lines = [f"# Research answer ({validated.status.value})", "", summary]
    if validated.data_classification.value != "historical":
        lines.extend(["", f"Data classification: {validated.data_classification.value}."])

    key_metrics = _format_key_metrics(validated)
    if key_metrics:
        lines.extend(["", "## Key Metrics", *key_metrics])

    sections = (
        (FindingKind.FACT, "Facts"),
        (FindingKind.CALCULATION, "Calculations"),
        (FindingKind.ANALYSIS, "Analysis"),
        (FindingKind.ASSUMPTION, "Assumptions"),
        (FindingKind.UNAVAILABLE, "Unavailable information"),
    )
    for kind, heading in sections:
        items = [finding for finding in validated.findings if finding.kind is kind]
        if not items:
            continue
        lines.extend(["", f"## {heading}"])
        for finding in items:
            lines.extend(_format_finding(finding, sources_by_id))

    lines.extend(_format_coverage(validated))

    limitations = [*validated.limitations, *omitted]
    if limitations:
        lines.extend(["", "## Limitations"])
        lines.extend(f"- {limitation}" for limitation in _unique(limitations))
    if validated.unavailable_items:
        lines.extend(["", "## Unavailable items"])
        lines.extend(f"- {item}" for item in _unique(validated.unavailable_items))
    if validated.source_references:
        lines.extend(["", "## Sources"])
        used_ids = {
            source_id
            for finding in validated.findings
            for source_id in finding.source_ids
        }
        for source in validated.source_references:
            if source.source_id in used_ids:
                lines.append(f"- {_format_source(source)}")

    return "\n".join(lines)


def _format_key_metrics(answer: ResearchAnswer) -> list[str]:
    by_prefix: dict[str, ResearchFinding] = {}
    for finding in answer.findings:
        prefix = finding.finding_id.rsplit(":", 1)[0]
        if prefix in _LIVE_METRIC_LABELS and prefix not in by_prefix:
            by_prefix[prefix] = finding
    lines: list[str] = []
    for prefix, label in _LIVE_METRIC_LABELS.items():
        finding = by_prefix.get(prefix)
        if finding is None:
            continue
        if finding.value is None:
            lines.append(f"- **{label}:** {finding.claim}")
            continue
        lines.append(f"- **{label}:** {_format_value(finding.value, finding.unit)}")
    return lines


def _format_finding(
    finding: ResearchFinding, sources_by_id: Mapping[str, SourceReference]
) -> list[str]:
    label = {
        FindingKind.FACT: "Fact",
        FindingKind.CALCULATION: "Calculation",
        FindingKind.ANALYSIS: "Analysis",
        FindingKind.ASSUMPTION: "Assumption",
        FindingKind.UNAVAILABLE: "Unavailable",
    }[finding.kind]
    lines = [f"- **{label}:** {finding.claim}"]
    if finding.value is not None:
        lines.append(f"  - Value: {_format_value(finding.value, finding.unit)}")
    if finding.period is not None:
        lines.append(f"  - Period: {_format_period(finding.period)}")
    if finding.calculation_definition:
        lines.append(f"  - Definition: {finding.calculation_definition}")
    if finding.source_ids:
        lines.append(
            "  - Sources: "
            + "; ".join(_format_source(sources_by_id[source_id]) for source_id in finding.source_ids)
        )
    if finding.kind in (FindingKind.FACT, FindingKind.CALCULATION):
        source_kinds = {
            sources_by_id[source_id].source_type.value for source_id in finding.source_ids
        }
        if "historical_market" in source_kinds:
            lines.append("  - Market data: historical")
        if "external_market" in source_kinds:
            lines.append("  - Market data: live/current")
    return lines


def _format_source(source: SourceReference) -> str:
    details = [source.source_id, source.title_or_name, source.source_uri_or_reference]
    if source.observation_time is not None:
        details.append(f"observed { _format_date_time(source.observation_time) }")
    if source.publication_date is not None:
        details.append(f"published {source.publication_date.isoformat()}")
    if source.retrieved_at is not None:
        details.append(f"retrieved {source.retrieved_at.isoformat()}")
    if source.page_number is not None:
        details.append(f"page {source.page_number}")
    if source.section_path:
        details.append(f"section {source.section_path}")
    return " — ".join(details)


def _format_coverage(answer: ResearchAnswer) -> list[str]:
    coverage = answer.coverage
    lines: list[str] = []
    if coverage.requested_period is not None:
        lines.extend(["", "## Coverage"])
        lines.append(
            f"- Requested: {coverage.requested_period.start.isoformat()} through "
            f"{coverage.requested_period.end.isoformat()}"
        )
        if coverage.returned_period is not None:
            lines.append(
                f"- Returned: {coverage.returned_period.start.isoformat()} through "
                f"{coverage.returned_period.end.isoformat()}"
            )
        if coverage.unobserved_calendar_dates:
            gaps = ", ".join(day.isoformat() for day in coverage.unobserved_calendar_dates)
            lines.append(f"- Unobserved calendar dates: {gaps}")
        lines.extend(f"- {note}" for note in coverage.notes)
    elif coverage.notes or coverage.unobserved_calendar_dates:
        lines.extend(["", "## Coverage"])
        lines.extend(f"- {note}" for note in coverage.notes)
        if coverage.unobserved_calendar_dates:
            gaps = ", ".join(day.isoformat() for day in coverage.unobserved_calendar_dates)
            lines.append(f"- Unobserved calendar dates: {gaps}")
    return lines


def _format_value(value: Any, unit: str | None) -> str:
    text = str(value)
    if not unit:
        return text
    if "/" in unit:
        prefix = unit.split("/", 1)[0]
        return f"{prefix} {text} ({unit})"
    return f"{text} {unit}"


def _format_period(period: Any) -> str:
    if hasattr(period, "start") and hasattr(period, "end"):
        return f"{period.start.isoformat()} through {period.end.isoformat()}"
    if isinstance(period, Mapping):
        start, end = period.get("start"), period.get("end")
        if start is not None and end is not None:
            return f"{start} through {end}"
    return _format_date_time(period)


def _format_date_time(value: Any) -> str:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def _numeric_tokens(text: str) -> set[str]:
    return {token.replace(",", "") for token in re.findall(r"(?<![A-Za-z])\d+(?:[,.]\d+)*(?![A-Za-z])", text)}


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(item for item in items if item.strip()))
