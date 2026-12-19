"""Single LangGraph workflow for routed, evidence-grounded research."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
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
    last_turn: dict[str, Any]


def build_research_graph(
    *,
    interpreter: Callable[[str], Mapping[str, Any]],
    tools: Mapping[str, Any],
    evidence_validator: Callable[[Any], Any],
    answer_generator: Callable[[Any], Any],
    default_historical_period: DateRange | None = None,
    max_retries: int = 0,
    checkpointer: object | None = None,
    known_symbols: Collection[str] | None = None,
):
    """Build and compile the research graph around injected boundaries.

    Agent roles (nodes): Planner/Interpreter -> Researcher/Retriever (collect)
    -> Critic/Validator -> Synthesizer. Critic may loop back to retrieval once.
    """

    workflow = StateGraph(ResearchState)
    known = {str(symbol).strip().upper() for symbol in (known_symbols or ()) if str(symbol).strip()}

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
            raw_question = question.strip()
            conversation = conversation_intent(raw_question)
            if conversation is not None:
                kind, reply = conversation
                interpretation = {
                    "question": raw_question,
                    "conversation_kind": kind,
                    "conversation_reply": reply,
                    "source_requirements": [],
                }
                return {
                    "question": raw_question,
                    "interpretation": interpretation,
                    "last_turn": {"question": raw_question, "interpretation": interpretation},
                    "trace_steps": _trace(state, "planner:conversation"),
                }
            prior_turn = state.get("last_turn") if isinstance(state.get("last_turn"), Mapping) else {}
            interpret_question = raw_question
            context = _followup_context(prior_turn, state.get("answer"), raw_question)
            if context:
                interpret_question = (
                    f"{raw_question}\n\nConversation context from the previous turn "
                    f"(use only to resolve references like 'that', 'its', or 'that month'):\n{context}"
                )
            interpreted = interpreter(interpret_question)
            if not isinstance(interpreted, Mapping):
                raise ValueError("request interpretation must be a mapping")
            interpretation = dict(interpreted)
            interpretation["question"] = raw_question
            if context:
                interpretation = _resolve_followup_interpretation(interpretation, prior_turn)
            requirements = _source_requirements(interpretation)
            augmented = _augment_source_requirements(raw_question, interpretation, requirements, known)
            interpretation["source_requirements"] = sorted(augmented)
            if "live_market_signal" in augmented:
                interpretation["live_market_symbol"] = _extract_live_symbol(
                    raw_question, interpretation
                )
            return {
                "question": raw_question,
                "interpretation": interpretation,
                "last_turn": {"question": raw_question, "interpretation": interpretation},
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
        if interpretation.get("conversation_reply"):
            return "conversation"
        if interpretation.get("investment_advice_requested") or _requests_personalized_advice(
            state.get("question", "")
        ):
            return "advice_limit"
        if interpretation.get("needs_clarification") or interpretation.get("clarification"):
            return "clarification"
        return "collect"

    def conversation_node(state: ResearchState) -> dict[str, Any]:
        interpretation = state.get("interpretation", {})
        reply = interpretation.get("conversation_reply")
        if not isinstance(reply, str) or not reply.strip():
            reply = _OFF_TOPIC_REPLY
        status = (
            ResearchAnswerStatus.COMPLETE.value
            if interpretation.get("conversation_kind") == "greeting"
            else ResearchAnswerStatus.UNAVAILABLE.value
        )
        return {
            "trace_steps": _trace(state, "conversation:reply"),
            "answer": _minimal_answer(
                request_id=_request_id(interpretation),
                status=status,
                summary=reply,
            ),
        }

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
                limitations=[],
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

        for source_kind in (
            "historical_market",
            "live_market_signal",
            "financial_document",
            "external_market",
        ):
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
            missing_notes = _missing_answer_notes(
                state.get("question", ""), state.get("findings") or []
            )
            if missing_notes and state.get("findings"):
                summary_text = str(answer.get("summary") or "").strip()
                answer["summary"] = " ".join([summary_text, *missing_notes]).strip()
                answer["unavailable_items"] = [
                    *(answer.get("unavailable_items") or []),
                    *missing_notes,
                ]
                if answer.get("status") == "complete":
                    answer["status"] = "partial"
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
    workflow.add_node("conversation", conversation_node)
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
            "conversation": "conversation",
            "advice_limit": "advice_limit",
            "clarification": "clarification",
            "collect": "collect",
            "failure": "failure",
        },
    )
    workflow.add_edge("conversation", END)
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
    "live_market_signal": "live_market_signal",
    "financial_document": "financial_document_search",
    "external_market": "external_market_lookup",
}
_SOURCE_LABEL = {
    "historical_market": "Historical market",
    "live_market_signal": "Live market signal",
    "financial_document": "Financial document",
    "external_market": "External market",
}

_STRONG_LIVE_PATTERNS = (
    r"\bgold\b",
    r"\bxau\b",
    r"\bsupport(?:\s*/\s*resistance)?\b",
    r"\bresistance\b",
    r"\brsi\b",
    r"\bmoving\s+average\b",
    r"\bsma[-_ ]?\d*\b",
    r"\btechnical\s+(?:signal|indicator)\b",
    r"\b(?:buy|sell|hold)\s+signal\b",
    r"\bbuy\s*/\s*sell\s*/\s*hold\b",
    r"\bprice\s+levels?\b",
    r"\blive\s+(?:price|market|signal|quote|data)\b",
    r"\bcurrent\s+market\s+price\b",
    r"\blatest\s+(?:close|price|quote)\b",
    r"\bright\s+now\b",
)
_GENERIC_LIVE_PATTERNS = (
    r"\bcurrent\s+(?:price|quote|market)\b",
    r"\btoday(?:'s)?\s+price\b",
    r"\breal[- ]time\b",
)
_TICKER_STOPWORDS = {"RSI", "SMA", "XAU", "USD", "PKR"}


_GREETING_REPLY = (
    "Hi! I'm doing well, thanks for asking—I'm PakFin, your AI financial research "
    "assistant for PSX stocks, live gold prices, and market research. How can I help today?"
)
_OFF_TOPIC_REPLY = (
    "I can't assist with this, as it falls outside the scope of PakFin—I'm here to help "
    "with PSX stocks, live gold prices, and market research."
)
_GREETING_RE = re.compile(
    r"^(?:(?:hi|hello|hey|hiya|good\s+(?:morning|afternoon|evening)"
    r"|how\s+are\s+you(?:\s+doing)?|who\s+are\s+you|what\s+can\s+you\s+do"
    r"|thanks(?:\s+(?:a\s+lot|so\s+much))?|thank\s+you(?:\s+(?:a\s+lot|so\s+much))?)"
    r"(?:\s+there)?[\s,]*)+$"
)
_OFF_TOPIC_RE = re.compile(
    "|".join(
        (
            r"\brecipe\b",
            r"\bbiryani\b",
            r"\bcook(?:ing)?\b",
            r"\bbake\b",
            r"\bweather\b",
            r"\btemperature\b",
            r"\bcricket\b",
            r"\bfootball\b",
            r"\bsoccer\b",
            r"\btennis\b",
            r"\bmovie\b",
            r"\bfilm\b",
            r"\bnetflix\b",
            r"\bjoke\b",
            r"\bpoem\b",
            r"\bsong\b",
            r"\bmusic\b",
            r"\bhomework\b",
            r"\bpython\b",
            r"\bjavascript\b",
            r"\bprogramming\b",
            r"\bdebug(?:ging)?\b",
            r"\bwrite\s+(?:me\s+)?(?:some\s+)?(?:code|program|script)\b",
            r"\btravel\b",
            r"\bflight\b",
            r"\bhotel\b",
            r"\brestaurant\b",
            r"\bvacation\b",
            r"\bvisit(?:ing)?\b",
            r"\btrip\b",
            r"\btrap\s+plan\b",
            r"\bplan(?:ning)?\s+(?:a\s+)?(?:trip|travel|visit|vacation)\b",
            r"\bcapital\s+of\b",
            r"\btranslate\b",
        )
    )
)
_OFF_TOPIC_WORDS = frozenset(
    {
        "recipe",
        "biryani",
        "cooking",
        "bake",
        "weather",
        "temperature",
        "cricket",
        "football",
        "soccer",
        "tennis",
        "movie",
        "film",
        "netflix",
        "joke",
        "poem",
        "song",
        "music",
        "homework",
        "python",
        "javascript",
        "programming",
        "debugging",
        "travel",
        "flight",
        "hotel",
        "restaurant",
        "vacation",
        "holiday",
        "tourist",
        "tourism",
        "itinerary",
        "visit",
        "trip",
        "verse",
        "novel",
        "sing",
        "recipe",
        "vist",
        "vesit",
        "trp",
    }
)
_FINANCE_SAFE_TOKENS = frozenset(
    {
        "about",
        "after",
        "analysis",
        "analyze",
        "average",
        "assets",
        "balance",
        "bank",
        "banks",
        "based",
        "close",
        "closing",
        "company",
        "companies",
        "compare",
        "current",
        "daily",
        "date",
        "dividend",
        "earnings",
        "equity",
        "exchange",
        "financial",
        "finance",
        "forecast",
        "fundamental",
        "gold",
        "high",
        "historical",
        "history",
        "hold",
        "index",
        "indices",
        "invest",
        "investment",
        "investor",
        "latest",
        "level",
        "levels",
        "liabilities",
        "live",
        "low",
        "market",
        "markets",
        "metric",
        "metrics",
        "money",
        "month",
        "monthly",
        "moving",
        "net",
        "open",
        "opening",
        "perform",
        "performance",
        "plan",
        "portfolio",
        "price",
        "prices",
        "profit",
        "profits",
        "rate",
        "rates",
        "range",
        "recommend",
        "report",
        "resistance",
        "return",
        "returns",
        "revenue",
        "risk",
        "sell",
        "share",
        "shares",
        "signal",
        "signals",
        "stock",
        "stocks",
        "support",
        "symbol",
        "symbols",
        "target",
        "tips",
        "total",
        "trade",
        "trades",
        "trading",
        "trend",
        "trends",
        "valuation",
        "value",
        "volume",
        "week",
        "weekly",
        "year",
        "yearly",
    }
)


def _edit_distance(left: str, right: str) -> int:
    if left == right:
        return 0
    if abs(len(left) - len(right)) > 1:
        return 2
    previous = list(range(len(right) + 1))
    for i, left_char in enumerate(left, start=1):
        current = [i]
        for j, right_char in enumerate(right, start=1):
            cost = 0 if left_char == right_char else 1
            current.append(
                min(
                    current[j - 1] + 1,
                    previous[j] + 1,
                    previous[j - 1] + cost,
                )
            )
        previous = current
    return previous[-1]


def _matches_off_topic_typo(normalized: str) -> bool:
    """Catch single-character typos in clearly non-financial requests."""
    for token in re.findall(r"[a-z]+", normalized):
        if token in _OFF_TOPIC_WORDS:
            return True
        if len(token) < 5 or token in _FINANCE_SAFE_TOKENS:
            continue
        for word in _OFF_TOPIC_WORDS:
            if len(word) < 5 or abs(len(token) - len(word)) > 1:
                continue
            if _edit_distance(token, word) <= 1:
                return True
    return False


_RANDOM_ENTITY_REQUEST_RE = re.compile(
    r"^(?:who\s+(?:is|was|are|were)|tell\s+me\s+about|where\s+is|who(?:'s| is)\s+the\s+ceo)"
)


_NON_FINANCIAL_FILLER = frozenset(
    {
        "a",
        "about",
        "after",
        "an",
        "and",
        "are",
        "based",
        "can",
        "current",
        "daily",
        "date",
        "for",
        "give",
        "i",
        "in",
        "is",
        "latest",
        "me",
        "month",
        "monthly",
        "my",
        "of",
        "on",
        "or",
        "please",
        "tell",
        "the",
        "to",
        "want",
        "was",
        "week",
        "weekly",
        "were",
        "what",
        "when",
        "where",
        "who",
        "you",
        "year",
        "yearly",
    }
)


def _has_financial_signal(question: str, normalized: str) -> bool:
    tokens = set(re.findall(r"[a-z]+", normalized))
    if (tokens & _FINANCE_SAFE_TOKENS) - _NON_FINANCIAL_FILLER:
        return True
    if re.search(r"\b(?:psx|kse|pkr|usd|rsi|sma|xau|gc=f|stock|share|gold|market)\b", normalized):
        return True
    # Uppercase ticker-like tokens (e.g., HBL, MEBL, GC=F) signal finance.
    for token in re.findall(r"\b[A-Z][A-Z0-9.\-]{1,5}\b", question):
        if token.isupper() and token not in {"PKR", "USD"}:
            return True
    # Dates/months usually accompany market questions, not random entities.
    if re.search(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b20\d{2}\b", normalized):
        return True
    return False


def conversation_intent(question: str) -> tuple[str, str] | None:
    """Return a deterministic greeting/off-topic reply before financial routing."""
    raw = str(question or "")
    normalized = re.sub(r"\s+", " ", raw.casefold()).strip()
    normalized = normalized.strip(" .,!?:;")
    if not normalized:
        return None
    if _GREETING_RE.fullmatch(normalized):
        return "greeting", _GREETING_REPLY
    if _OFF_TOPIC_RE.search(normalized) or _matches_off_topic_typo(normalized):
        return "off_topic", _OFF_TOPIC_REPLY
    if _RANDOM_ENTITY_REQUEST_RE.search(normalized) and not _has_financial_signal(raw, normalized):
        return "off_topic", _OFF_TOPIC_REPLY
    return None


def is_conversation_question(question: str) -> bool:
    """Whether a question is handled as non-financial conversation."""
    return conversation_intent(question) is not None


_FOLLOWUP_PATTERNS = (
    r"\bbased on (?:that|this|it|your answer)\b",
    r"\bwhat about (?:that|it|its|the)\b",
    r"\bsame (?:stock|company|symbol|month|period|range)\b",
    r"\bthat (?:month|stock|company|symbol|period|range)\b",
    r"\bits risk range\b",
    r"\bin that month\b",
)


def _is_followup_question(question: str) -> bool:
    normalized = re.sub(r"\s+", " ", question.casefold()).strip()
    if any(re.search(pattern, normalized) for pattern in _FOLLOWUP_PATTERNS):
        return True
    if re.match(r"^(?:and|what about|how about)\b", normalized) and re.search(
        r"\b(?:its|it|that|those|them|their|same|previous|earlier)\b", normalized
    ):
        return True
    return False


def _followup_context(
    prior_turn: Mapping[str, Any], prior_answer: Any, question: str
) -> str:
    if not _is_followup_question(question):
        return ""
    parts: list[str] = []
    previous_question = prior_turn.get("question")
    if isinstance(previous_question, str) and previous_question.strip():
        parts.append(f"Previous question: {previous_question.strip()}")
    interpretation = prior_turn.get("interpretation")
    if isinstance(interpretation, Mapping):
        for key in (
            "symbols",
            "date_range",
            "live_market_symbol",
            "metrics",
            "source_requirements",
        ):
            value = interpretation.get(key)
            if value:
                parts.append(f"Previous {key}: {value}")
    if isinstance(prior_answer, Mapping):
        status = str(prior_answer.get("status") or "").casefold()
        summary = prior_answer.get("summary")
        if status != "needs_clarification" and isinstance(summary, str) and summary.strip():
            parts.append(f"Previous answer summary: {summary.strip()}")
    return "; ".join(parts)


def _resolve_followup_interpretation(
    interpretation: dict[str, Any], prior_turn: Mapping[str, Any]
) -> dict[str, Any]:
    if not (interpretation.get("needs_clarification") or interpretation.get("clarification")):
        return interpretation
    prior = prior_turn.get("interpretation")
    if not isinstance(prior, Mapping):
        return interpretation
    for key in ("symbols", "date_range", "live_market_symbol"):
        if not interpretation.get(key) and prior.get(key):
            interpretation[key] = prior.get(key)
    if not (interpretation.get("symbols") or interpretation.get("live_market_symbol")):
        return interpretation
    interpretation["needs_clarification"] = False
    interpretation["clarification"] = None
    requirements = list(interpretation.get("source_requirements") or [])
    prior_requirements = prior.get("source_requirements")
    if isinstance(prior_requirements, (list, tuple, set)):
        requirements.extend(str(item) for item in prior_requirements)
    if interpretation.get("symbols"):
        requirements.append("historical_market")
    interpretation["source_requirements"] = sorted(set(requirements))
    return interpretation


def _missing_answer_notes(question: str, findings: list[Any]) -> list[str]:
    normalized = re.sub(r"\s+", " ", question.casefold()).strip()
    claims = " ".join(
        str(item.get("claim") or "")
        for item in findings
        if isinstance(item, Mapping)
    ).casefold()
    notes: list[str] = []
    if re.search(r"\bnet\s+profit\b", normalized) and "net profit" not in claims:
        notes.append(
            "The exact net profit figure requested is unavailable in the validated evidence."
        )
    elif (
        re.search(r"\b(?:revenue|earnings|eps|dividend|total\s+assets|liabilities|equity)\b", normalized)
        and not re.search(
            r"\b(?:revenue|earnings|eps|dividend|total\s+assets|liabilities|equity)\b", claims
        )
    ):
        notes.append(
            "The requested company fundamental figure is unavailable in the validated evidence."
        )
    asks_future_price = (
        bool(re.search(r"\b(?:next\s+month|next\s+year|future)\b", normalized))
        and bool(re.search(r"\b(?:price|stock|share)\b", normalized))
    ) or bool(re.search(r"\b(?:price\s+forecast|predict|price\s+target)\b", normalized))
    if asks_future_price:
        notes.append(
            "A future stock price forecast is unavailable; PakFin does not predict future prices."
        )
    return notes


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


def _augment_source_requirements(
    question: str,
    interpretation: Mapping[str, Any],
    requirements: set[str],
    known_symbols: Collection[str],
) -> set[str]:
    normalized = re.sub(r"\s+", " ", question.casefold()).strip()
    augmented = set(requirements)
    if any(re.search(pattern, normalized) for pattern in _STRONG_LIVE_PATTERNS):
        augmented.add("live_market_signal")

    explicit_live_request = bool(requirements) or bool(interpretation.get("include_live_data"))
    if not explicit_live_request and any(
        re.search(pattern, normalized) for pattern in _GENERIC_LIVE_PATTERNS
    ):
        augmented.add("live_market_signal")

    if not explicit_live_request and known_symbols:
        candidates = _ticker_candidates(question, known_symbols)
        if candidates:
            augmented.add("live_market_signal")
    return augmented


def _ticker_candidates(question: str, known_symbols: Collection[str]) -> list[str]:
    known = {str(symbol).strip().upper() for symbol in known_symbols}
    candidates: list[str] = []
    for token in re.findall(r"\b[A-Z][A-Z0-9.\-]{1,6}\b", question):
        upper = token.upper()
        if upper in known or upper in _TICKER_STOPWORDS:
            continue
        candidates.append(upper)
    return list(dict.fromkeys(candidates))


def _extract_live_symbol(question: str, interpretation: Mapping[str, Any]) -> str:
    explicit = interpretation.get("live_market_symbol")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()

    symbols = interpretation.get("symbols")
    if isinstance(symbols, (list, tuple)):
        for symbol in symbols:
            if isinstance(symbol, str) and symbol.strip():
                return symbol.strip()

    normalized = question.casefold()
    if re.search(r"\bgold\b|\bxau\b", normalized):
        return "gold"
    if "gc=f" in normalized:
        return "GC=F"

    candidates = _ticker_candidates(question, ())
    if candidates:
        return candidates[0]
    return ""


def _tool_payload(
    source_kind: str, question: str, interpretation: Mapping[str, Any]
) -> dict[str, Any]:
    symbols = interpretation.get("symbols") or []
    symbol = symbols[0] if isinstance(symbols, (list, tuple)) and symbols else ""
    date_range = interpretation.get("date_range")
    metrics = interpretation.get("metrics") or ["close"]
    if source_kind == "financial_document":
        return {"question": question, "symbols": symbols or None, "date_range": date_range}
    if source_kind == "live_market_signal":
        return {"symbol": _extract_live_symbol(question, interpretation)}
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
    if source_kind == "live_market_signal":
        return _live_signal_result(result)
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


def _live_signal_result(
    result: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[str], Any]:
    if result.get("source") not in ("yfinance_live", "cache_fallback"):
        return [], [], ["Live market data was unavailable."], [], None
    if result.get("latest_close") is None:
        return [], [], ["Live market data did not contain a close price."], [], None

    ticker = str(result.get("ticker") or result.get("symbol") or "market")
    as_of = result.get("as_of")
    source_id = f"live_market:{ticker}:{as_of or 'unknown'}"
    source = {
        "source_id": source_id,
        "source_type": SourceType.EXTERNAL_MARKET.value,
        "title_or_name": f"yfinance {result.get('source')} ({ticker})",
        "source_uri_or_reference": f"yfinance:{ticker}",
        "observation_time": as_of,
        "publication_date": None,
        "retrieved_at": result.get("retrieved_at")
        or datetime.now(timezone.utc).isoformat(),
        "page_number": None,
        "section_path": None,
    }
    currency = result.get("currency") or "price"
    period = str(as_of) if as_of is not None else None
    findings: list[dict[str, Any]] = []

    def add_finding(
        finding_id: str,
        claim: str,
        value: Any,
        unit: str | None,
        definition: str | None,
        kind: str = "calculation",
    ) -> None:
        if value is None:
            return
        findings.append(
            {
                "finding_id": f"{finding_id}:{ticker}",
                "kind": kind,
                "claim": claim,
                "value": value,
                "unit": unit,
                "period": period,
                "source_ids": [source_id],
                "calculation_definition": definition,
                "evidence_status": "verified",
            }
        )

    add_finding(
        "live:latest_close",
        f"{ticker} latest close was {result.get('latest_close')}.",
        result.get("latest_close"),
        currency,
        "Most recent daily closing price from the live market feed.",
        "fact",
    )
    add_finding(
        "live:previous_close",
        f"{ticker} previous close was {result.get('previous_close')}.",
        result.get("previous_close"),
        currency,
        "Prior daily closing price from the live market feed.",
        "fact",
    )
    add_finding(
        "live:daily_change",
        f"{ticker} daily change was {result.get('daily_change_pct')}%.",
        result.get("daily_change_pct"),
        "%",
        "(latest close - previous close) / previous close * 100.",
    )
    add_finding(
        "live:sma20",
        f"{ticker} SMA20 was {result.get('sma_20')}.",
        result.get("sma_20"),
        currency,
        "20-session simple moving average of closing prices.",
    )
    add_finding(
        "live:sma50",
        f"{ticker} SMA50 was {result.get('sma_50')}.",
        result.get("sma_50"),
        currency,
        "50-session simple moving average of closing prices.",
    )
    add_finding(
        "live:rsi14",
        f"{ticker} RSI14 was {result.get('rsi_14')}.",
        result.get("rsi_14"),
        "index",
        "14-session Wilder RSI from closing prices.",
    )
    add_finding(
        "live:support30",
        f"{ticker} 30-day support was {result.get('support_30d')}.",
        result.get("support_30d"),
        currency,
        "Lowest low across the most recent 30 price observations.",
    )
    add_finding(
        "live:resistance30",
        f"{ticker} 30-day resistance was {result.get('resistance_30d')}.",
        result.get("resistance_30d"),
        currency,
        "Highest high across the most recent 30 price observations.",
    )
    if result.get("trend") and result.get("signal"):
        findings.append(
            {
                "finding_id": f"live:signal:{ticker}",
                "kind": "analysis",
                "claim": (
                    f"Rule-based trend is {result['trend']} and signal is "
                    f"{result['signal']} for {ticker}."
                ),
                "value": None,
                "unit": None,
                "period": period,
                "source_ids": [source_id],
                "calculation_definition": None,
                "evidence_status": "verified",
            }
        )
    reasons = result.get("reasons") or []
    if reasons:
        findings.append(
            {
                "finding_id": f"live:reasons:{ticker}",
                "kind": "analysis",
                "claim": f"Signal reasons: {' | '.join(str(item) for item in reasons)}",
                "value": None,
                "unit": None,
                "period": period,
                "source_ids": [source_id],
                "calculation_definition": None,
                "evidence_status": "verified",
            }
        )

    notes = [f"Live market source: {result.get('source')}."]
    disclaimer = result.get("disclaimer")
    if isinstance(disclaimer, str) and disclaimer.strip():
        notes.append(disclaimer)
    return findings, [source], notes, [], None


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
