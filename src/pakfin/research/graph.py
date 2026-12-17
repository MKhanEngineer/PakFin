"""Single LangGraph workflow for routed, evidence-grounded research."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime, timezone
import re
from typing import Any, TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from pakfin.schemas import DateRange, ResearchAnswer, ResearchAnswerStatus, SourceType


class ResearchState(TypedDict, total=False):
    """State shared by the explicit research workflow nodes."""

    question: str
    interpretation: dict[str, Any]
    findings: list[dict[str, Any]]
    source_references: list[dict[str, Any]]
    unavailable_items: list[str]
    limitations: list[str]
    coverage: dict[str, Any]
    status: str
    candidate: dict[str, Any]
    validated: dict[str, Any]
    answer: dict[str, Any]
    error: str
    retry_count: int
    critique: str
    trace_steps: list[str]
    tool_calls: list[str]


def build_research_graph(
    *,
    interpreter: Callable[[str], Mapping[str, Any]],
    tools: Mapping[str, Any],
    evidence_validator: Callable[[Any], Any],
    answer_generator: Callable[[Any], Any],
    default_historical_period: DateRange | None = None,
    max_retries: int = 0,
    checkpointer: object | None = None,
):
    """Build and compile the research graph around injected boundaries.

    Agent roles (nodes): Planner/Interpreter -> Researcher/Retriever (collect)
    -> Critic/Validator -> Synthesizer. Critic may loop back to retrieval once.
    """

    workflow = StateGraph(ResearchState)

    def _trace(state: ResearchState, step: str) -> list[str]:
        steps = list(state.get("trace_steps") or [])
        steps.append(step)
        return steps

    def interpret_node(state: ResearchState) -> dict[str, Any]:
        question = state.get("question", "")
        if not isinstance(question, str) or not question.strip():
            return {
                "question": question if isinstance(question, str) else "",
                "error": "A non-empty research question is required.",
                "trace_steps": _trace(state, "planner:interpret"),
            }
        try:
            interpreted = interpreter(question.strip())
            if not isinstance(interpreted, Mapping):
                raise ValueError("request interpretation must be a mapping")
            interpretation = dict(interpreted)
            interpretation.setdefault("question", question.strip())
            return {
                "question": question.strip(),
                "interpretation": interpretation,
                "trace_steps": _trace(state, "planner:interpret"),
            }
        except Exception:
            return {
                "question": question.strip(),
                "error": "The research request could not be interpreted safely.",
                "trace_steps": _trace(state, "planner:interpret"),
            }

    def route_after_interpret(state: ResearchState) -> str:
        if state.get("error"):
            return "failure"
        interpretation = state.get("interpretation", {})
        if interpretation.get("investment_advice_requested") or _requests_personalized_advice(
            state.get("question", "")
        ):
            return "advice_limit"
        if interpretation.get("needs_clarification") or interpretation.get("clarification"):
            return "clarification"
        return "collect"

    def advice_limit_node(state: ResearchState) -> dict[str, Any]:
        message = (
            "PakFin provides general financial research information, not personalized "
            "investment advice, and cannot guarantee returns. You can ask for sourced "
            "historical data or document evidence instead."
        )
        return {
            "trace_steps": _trace(state, "policy:advice_limit"),
            "answer": _minimal_answer(
                request_id=_request_id(state.get("interpretation", {})),
                status=ResearchAnswerStatus.UNAVAILABLE.value,
                summary=message,
                unavailable_items=[
                    "Personalized investment instructions and guaranteed returns are unavailable."
                ],
                limitations=[message],
            )
        }

    def clarification_node(state: ResearchState) -> dict[str, Any]:
        interpretation = state.get("interpretation", {})
        prompt = interpretation.get("clarification")
        if not isinstance(prompt, str) or not prompt.strip():
            prompt = "Please clarify the company, period, or information needed."
        request_id = _request_id(interpretation)
        return {
            "trace_steps": _trace(state, "planner:clarification"),
            "answer": _minimal_answer(
                request_id=request_id,
                status=ResearchAnswerStatus.NEEDS_CLARIFICATION.value,
                summary=prompt,
                limitations=[prompt],
            )
        }

    def collect_node(state: ResearchState) -> dict[str, Any]:
        """Researcher/Retriever node: collect evidence via configured tools."""
        interpretation = state["interpretation"]
        question = state["question"]
        request_id = _request_id(interpretation)
        requirements = _source_requirements(interpretation)
        tool_interpretation = dict(interpretation)
        if (
            default_historical_period is not None
            and "historical_market" in requirements
            and not tool_interpretation.get("date_range")
        ):
            tool_interpretation["date_range"] = default_historical_period.model_dump(
                mode="json"
            )
        findings: list[dict[str, Any]] = []
        sources: list[dict[str, Any]] = []
        unavailable: list[str] = []
        limitations: list[str] = []
        coverage: dict[str, Any] = {
            "requested_period": tool_interpretation.get("date_range"),
            "returned_period": None,
            "unobserved_calendar_dates": [],
            "notes": [],
        }
        if state.get("critique"):
            limitations.append(f"Critic requested refinement: {state['critique']}")
        trace_steps = _trace(state, "researcher:collect")
        tool_calls = list(state.get("tool_calls") or [])

        for source_kind in ("historical_market", "financial_document", "external_market"):
            if source_kind not in requirements:
                continue
            tool_name = _TOOL_FOR_SOURCE[source_kind]
            research_tool = tools.get(tool_name)
            if research_tool is None:
                unavailable.append(f"{_SOURCE_LABEL[source_kind]} source is not configured.")
                continue
            payload = _tool_payload(source_kind, question, tool_interpretation)
            try:
                tool_calls.append(tool_name)
                result = research_tool.invoke(payload)
                new_findings, new_sources, notes, gaps, returned_period = _normalize_tool_result(
                    source_kind, result
                )
                findings.extend(new_findings)
                sources.extend(new_sources)
                limitations.extend(notes)
                coverage["notes"].extend(notes)
                coverage["unobserved_calendar_dates"].extend(gaps)
                if returned_period is not None:
                    coverage["returned_period"] = _merge_periods(
                        coverage.get("returned_period"), returned_period
                    )
                if not new_findings:
                    unavailable.append(
                        f"No {_SOURCE_LABEL[source_kind].lower()} evidence was available."
                    )
            except Exception:
                unavailable.append(
                    f"{_SOURCE_LABEL[source_kind]} information for this request "
                    f"could not be retrieved: {question.strip()}"
                )

        if unavailable and findings:
            status = ResearchAnswerStatus.PARTIAL.value
        elif unavailable:
            status = ResearchAnswerStatus.UNAVAILABLE.value
        else:
            status = ResearchAnswerStatus.COMPLETE.value
        return {
            "findings": findings,
            "source_references": sources,
            "unavailable_items": unavailable,
            "limitations": limitations,
            "coverage": coverage,
            "status": status,
            "candidate": _candidate_answer(
                request_id=request_id,
                question=question,
                status=status,
                findings=findings,
                sources=sources,
                unavailable=unavailable,
                limitations=limitations,
                coverage=coverage,
            ),
            "trace_steps": trace_steps,
            "tool_calls": tool_calls,
        }

    def validate_node(state: ResearchState) -> dict[str, Any]:
        """Critic/Fact-checker node: validate evidence grounding."""
        try:
            validated = evidence_validator(state["candidate"])
            if isinstance(validated, ResearchAnswer):
                validated = validated.model_dump(mode="json")
            elif hasattr(validated, "model_dump"):
                validated = validated.model_dump(mode="json")
            if not isinstance(validated, Mapping):
                raise ValueError("evidence validator returned an invalid answer")
            return {
                "validated": dict(validated),
                "error": None,
                "trace_steps": _trace(state, "critic:validate"),
            }
        except Exception:
            return {
                "error": "Candidate evidence could not be validated.",
                "trace_steps": _trace(state, "critic:validate"),
                "answer": _minimal_answer(
                    request_id=_request_id(state.get("interpretation", {})),
                    status=ResearchAnswerStatus.UNAVAILABLE.value,
                    summary="The available evidence could not be validated.",
                    unavailable_items=["Evidence validation failed."],
                    limitations=["No answer was generated from unvalidated evidence."],
                ),
            }

    def route_after_validate(state: ResearchState) -> str:
        if not state.get("error"):
            return "compose"
        retry_count = int(state.get("retry_count") or 0)
        interpretation = state.get("interpretation", {})
        if retry_count < max_retries and not interpretation.get("needs_clarification"):
            return "retry_collect"
        return "failure"

    def retry_collect_node(state: ResearchState) -> dict[str, Any]:
        retry_count = int(state.get("retry_count") or 0) + 1
        critique = state.get("error") or "Evidence validation failed; retrieve more grounded evidence."
        return {
            "retry_count": retry_count,
            "critique": critique,
            "error": None,
            "answer": None,
            "findings": [],
            "source_references": [],
            "unavailable_items": [],
            "limitations": [],
            "coverage": {},
            "candidate": None,
            "validated": None,
            "trace_steps": _trace(state, "critic:retry_collect"),
        }

    def compose_node(state: ResearchState) -> dict[str, Any]:
        """Synthesizer node: compose answer only from validated evidence."""
        try:
            generated = answer_generator(state["validated"])
            if isinstance(generated, ResearchAnswer):
                answer = generated.model_dump(mode="json")
            elif hasattr(generated, "model_dump"):
                answer = generated.model_dump(mode="json")
            elif isinstance(generated, Mapping):
                answer = dict(generated)
            else:
                raise ValueError("answer generator returned an invalid answer")
            # Preserve graph-level unavailable/partial status even if a simple
            # answer boundary omits it or defaults to complete.
            answer.setdefault("status", state.get("status", "complete"))
            if state.get("status") in ("partial", "unavailable"):
                answer["status"] = state["status"]
            answer.setdefault("unavailable_items", state.get("unavailable_items", []))
            answer.setdefault("limitations", state.get("limitations", []))
            return {"answer": answer, "trace_steps": _trace(state, "synthesizer:compose")}
        except Exception:
            return {
                "trace_steps": _trace(state, "synthesizer:compose"),
                "answer": _minimal_answer(
                    request_id=_request_id(state.get("interpretation", {})),
                    status=ResearchAnswerStatus.UNAVAILABLE.value,
                    summary="A research answer could not be generated safely.",
                    unavailable_items=["Answer generation failed."],
                    limitations=["Validated evidence is retained, but no answer was composed."],
                )
            }

    def failure_node(state: ResearchState) -> dict[str, Any]:
        error = state.get("error") or "Research workflow failed safely."
        return {
            "trace_steps": _trace(state, "failure"),
            "answer": _minimal_answer(
                request_id=str(uuid4()),
                status=ResearchAnswerStatus.UNAVAILABLE.value,
                summary=error,
                unavailable_items=[error],
                limitations=["No unsupported claim was produced."],
            )
        }

    workflow.add_node("interpret", interpret_node)
    workflow.add_node("advice_limit", advice_limit_node)
    workflow.add_node("clarification", clarification_node)
    workflow.add_node("collect", collect_node)
    workflow.add_node("validate", validate_node)
    workflow.add_node("retry_collect", retry_collect_node)
    workflow.add_node("compose", compose_node)
    workflow.add_node("failure", failure_node)
    workflow.add_edge(START, "interpret")
    workflow.add_conditional_edges(
        "interpret",
        route_after_interpret,
        {
            "advice_limit": "advice_limit",
            "clarification": "clarification",
            "collect": "collect",
            "failure": "failure",
        },
    )
    workflow.add_edge("advice_limit", END)
    workflow.add_edge("clarification", END)
    workflow.add_edge("collect", "validate")
    workflow.add_conditional_edges(
        "validate",
        route_after_validate,
        {"failure": "failure", "compose": "compose", "retry_collect": "retry_collect"},
    )
    workflow.add_edge("retry_collect", "collect")
    workflow.add_edge("compose", END)
    workflow.add_edge("failure", END)
    return workflow.compile(checkpointer=checkpointer)


_TOOL_FOR_SOURCE = {
    "historical_market": "historical_price_lookup",
    "financial_document": "financial_document_search",
    "external_market": "external_market_lookup",
}
_SOURCE_LABEL = {
    "historical_market": "Historical market",
    "financial_document": "Financial document",
    "external_market": "External market",
}


def _requests_personalized_advice(question: str) -> bool:
    normalized = re.sub(r"\s+", " ", question.casefold()).strip()
    patterns = (
        r"\bshould i (?:buy|sell|hold|invest)\b",
        r"\b(?:guaranteed?|guarantee)\s+(?:a\s+)?(?:returns?|profits?)\b",
        r"\bpersonal(?:ized)? investment advice\b",
        r"\bwhat (?:stock|share|company) should i (?:buy|sell|invest in)\b",
        r"\brecommend (?:a\s+)?(?:stock|share|investment|portfolio) to me\b",
    )
    return any(re.search(pattern, normalized) for pattern in patterns)


def _source_requirements(interpretation: Mapping[str, Any]) -> set[str]:
    raw = interpretation.get("source_requirements", ())
    if not isinstance(raw, (list, tuple, set)):
        raw = ()
    requirements = {str(item) for item in raw}
    intent = str(interpretation.get("intent", ""))
    if intent == "historical_prices":
        requirements.add("historical_market")
    if intent == "report":
        requirements.add("financial_document")
    if interpretation.get("include_live_data"):
        requirements.add("external_market")
    return requirements & set(_TOOL_FOR_SOURCE)


def _tool_payload(
    source_kind: str, question: str, interpretation: Mapping[str, Any]
) -> dict[str, Any]:
    symbols = interpretation.get("symbols") or []
    symbol = symbols[0] if isinstance(symbols, (list, tuple)) and symbols else ""
    date_range = interpretation.get("date_range")
    metrics = interpretation.get("metrics") or ["close"]
    if source_kind == "financial_document":
        return {"question": question, "symbols": symbols or None, "date_range": date_range}
    if source_kind == "historical_market":
        payload: dict[str, Any] = {"symbol": symbol}
        if isinstance(date_range, Mapping):
            payload["start_date"] = date_range.get("start")
            payload["end_date"] = date_range.get("end")
        elif isinstance(date_range, (list, tuple)) and len(date_range) == 2:
            payload["start_date"], payload["end_date"] = date_range
        return payload
    period: Any = date_range if date_range is not None else "current"
    return {"symbol": symbol, "metrics": metrics, "period": period}


def _normalize_tool_result(
    source_kind: str, result: Any
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[str], Any]:
    if hasattr(result, "model_dump"):
        result = result.model_dump(mode="json")
    if not isinstance(result, Mapping):
        if source_kind == "financial_document" and isinstance(result, (list, tuple)):
            return _document_records(result)
        raise ValueError("research tool returned an invalid result")

    if "findings" in result or "source_references" in result:
        return (
            list(result.get("findings", [])),
            list(result.get("source_references", [])),
            list(result.get("notes", [])),
            list(result.get("unobserved_calendar_dates", [])),
            result.get("actual_period") or result.get("returned_period"),
        )
    if source_kind == "historical_market":
        findings: list[dict[str, Any]] = []
        sources: list[dict[str, Any]] = []
        for observation in result.get("observations", []):
            if not isinstance(observation, Mapping):
                continue
            source_id = observation.get("source_id")
            observation_date = observation.get("observation_date")
            close = observation.get("close")
            if not source_id or observation_date is None or close is None:
                continue
            finding_id = f"finding:{source_id}"
            findings.append(
                {
                    "finding_id": finding_id,
                    "kind": "fact",
                    "claim": f"{result.get('symbol', '')} closed at {close} on {observation_date}.",
                    "value": close,
                    "unit": "PKR/share",
                    "period": str(observation_date),
                    "source_ids": [source_id],
                    "calculation_definition": None,
                    "evidence_status": "verified",
                }
            )
            source_uri = str(source_id)
            sources.append(
                {
                    "source_id": source_id,
                    "source_type": SourceType.HISTORICAL_MARKET.value,
                    "title_or_name": "PSX historical prices",
                    "source_uri_or_reference": source_uri,
                    "observation_time": date.fromisoformat(str(observation_date)),
                    "publication_date": None,
                    "retrieved_at": observation.get("retrieved_at"),
                    "page_number": None,
                    "section_path": None,
                }
            )
        return (
            findings,
            sources,
            list(result.get("notes", [])),
            list(result.get("unobserved_calendar_dates", [])),
            result.get("actual_period"),
        )
    if source_kind == "financial_document":
        return _document_records(result.get("records", []))
    if source_kind == "external_market":
        if result.get("status") != "validated":
            return [], [], ["External provider returned no validated result."], [], None
        source_id = result.get("source_uri_or_reference")
        if not source_id:
            raise ValueError("external result is missing source identity")
        metric = result.get("metric", "market metric")
        value = result.get("value")
        symbol = result.get("symbol", "")
        finding = {
            "finding_id": f"finding:{source_id}",
            "kind": "fact",
            "claim": f"{symbol} {metric} was {value}.",
            "value": value,
            "unit": result.get("currency_or_unit"),
            "period": str(result.get("observation_time")),
            "source_ids": [source_id],
            "calculation_definition": None,
            "evidence_status": "verified",
        }
        source = {
            "source_id": source_id,
            "source_type": SourceType.EXTERNAL_MARKET.value,
            "title_or_name": result.get("provider_id", ""),
            "source_uri_or_reference": source_id,
            "observation_time": result.get("observation_time"),
            "publication_date": None,
            "retrieved_at": result.get("retrieved_at"),
            "page_number": None,
            "section_path": None,
        }
        return [finding], [source], [], [], None
    return [], [], [], [], None


def _document_records(records: Any):
    findings: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    if not isinstance(records, (list, tuple)):
        return findings, sources, [], [], None
    for record in records:
        if not isinstance(record, Mapping):
            continue
        source_id = (
            record.get("source_id")
            or record.get("chunk_id")
            or record.get("document_id")
        )
        text = record.get("text")
        document_id = record.get("document_id") or source_id
        if not source_id or not document_id or not isinstance(text, str) or not text.strip():
            continue
        source_uri = (
            record.get("source_uri_or_reference")
            or record.get("source_uri")
            or str(document_id)
        )
        findings.append(
            {
                "finding_id": f"finding:{source_id}",
                "kind": "fact",
                "claim": text.strip(),
                "value": None,
                "unit": None,
                "period": record.get("publication_date"),
                "source_ids": [str(source_id)],
                "calculation_definition": None,
                "evidence_status": "verified",
            }
        )
        sources.append(
            {
                "source_id": str(source_id),
                "source_type": SourceType.FINANCIAL_DOCUMENT.value,
                "title_or_name": str(
                    record.get("title_or_name") or record.get("title") or document_id
                ),
                "source_uri_or_reference": str(source_uri),
                "observation_time": None,
                "publication_date": record.get("publication_date"),
                "retrieved_at": record.get("retrieved_at"),
                "page_number": record.get("page_number"),
                "section_path": record.get("section_path"),
            }
        )
    return findings, sources, [], [], None


def _candidate_answer(
    *,
    request_id: str,
    question: str,
    status: str,
    findings: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    unavailable: list[str],
    limitations: list[str],
    coverage: dict[str, Any],
) -> dict[str, Any]:
    kinds = {source.get("source_type") for source in sources}
    if kinds == {SourceType.HISTORICAL_MARKET.value} or not kinds:
        classification = "historical"
    elif kinds == {SourceType.EXTERNAL_MARKET.value}:
        classification = "live"
    else:
        classification = "mixed"
    return {
        "request_id": request_id,
        "status": status,
        "summary": f"Research evidence collected for: {question}",
        "findings": findings,
        "source_references": sources,
        "coverage": coverage,
        "unavailable_items": unavailable,
        "limitations": limitations,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_classification": classification,
    }


def _minimal_answer(
    *,
    request_id: str,
    status: str,
    summary: str,
    unavailable_items: list[str] | None = None,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "status": status,
        "summary": summary,
        "findings": [],
        "source_references": [],
        "coverage": {
            "requested_period": None,
            "returned_period": None,
            "unobserved_calendar_dates": [],
            "notes": [],
        },
        "unavailable_items": unavailable_items or [],
        "limitations": limitations or [],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_classification": "historical",
    }


def _request_id(interpretation: Mapping[str, Any]) -> str:
    request_id = interpretation.get("request_id")
    return str(request_id).strip() if request_id else str(uuid4())


def _merge_periods(current: Any, new: Any) -> Any:
    if current is None:
        return new
    if not isinstance(current, Mapping) or not isinstance(new, Mapping):
        return current
    start_values = [value for value in (current.get("start"), new.get("start")) if value]
    end_values = [value for value in (current.get("end"), new.get("end")) if value]
    return {
        "start": min(start_values) if start_values else None,
        "end": max(end_values) if end_values else None,
    }
