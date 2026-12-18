"""Streamlit entrypoint for PakFin research and historical price search."""

from datetime import datetime, timezone
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
import streamlit as st

from pakfin.config import Settings, get_settings
from pakfin.data.csv_loader import HistoricalDataset, load_historical_dataset
from pakfin.providers.financial_data import FinancialDataProvider
from pakfin.research.evidence import validate_evidence
from pakfin.research.graph import build_research_graph
from langgraph.checkpoint.memory import MemorySaver
from pakfin.research.model_factory import create_chat_model
from pakfin.retrieval import ChromaDocumentRetriever
from pakfin.schemas import DateRange, ResearchIntent
from pakfin.tools.research_tools import build_research_tools
from pakfin.ui.views import render_historical_search, render_research_ui


class _ResearchInterpretation(BaseModel):
    """Structured routing decision returned by the configured chat model."""

    model_config = ConfigDict(extra="forbid")

    intent: ResearchIntent
    symbols: list[str] = Field(default_factory=list)
    date_range: DateRange | None = None
    metrics: list[str] = Field(default_factory=list)
    source_requirements: list[
        Literal[
            "historical_market",
            "live_market_signal",
            "financial_document",
            "external_market",
        ]
    ] = Field(default_factory=list)
    live_market_symbol: str | None = None
    include_live_data: bool = False
    investment_advice_requested: bool = False
    needs_clarification: bool = False
    clarification: str | None = None


class _ResearchAnalysisClaim(BaseModel):
    """One qualitative trend statement linked to supplied source rows."""

    claim: str
    source_ids: list[str]


class _ResearchSynthesis(BaseModel):
    """Concise answer composed only from validated evidence."""

    summary: str
    analysis: list[_ResearchAnalysisClaim]


def build_configured_research_graph(
    dataset: HistoricalDataset,
    *,
    settings: Settings | None = None,
    provider: FinancialDataProvider | None = None,
    document_retriever: object | None = None,
    checkpointer: object | None = None,
):
    """Assemble the graph from existing tools and configuration boundaries."""
    model = create_chat_model(settings=settings)
    structured_interpreter = model.with_structured_output(_ResearchInterpretation)
    structured_synthesizer = model.with_structured_output(_ResearchSynthesis)

    def interpret(question: str) -> dict[str, object]:
        response = structured_interpreter.invoke(
            "Interpret this financial research request. Return only routing metadata: "
            "intent, symbols, optional date range and metrics, required evidence source "
            "types, the live market symbol when live market data is needed, whether live "
            "data is requested, and a clarification question if identity/period/metric "
            "meaning is essential but ambiguous. Use historical_market only for PSX CSV "
            "symbols; use live_market_signal for gold, global tickers, live prices, "
            "support/resistance, RSI, moving averages, and technical signals. Set "
            "investment_advice_requested for guaranteed-return or personalized "
            "buy/sell/investment instructions. "
            "If prior-turn conversation context is supplied, use it to resolve "
            "references such as 'that', 'its', or 'that month'; carry forward the "
            "resolved symbol, period, and metric intent without asking again. "
            "If the question asks for unavailable company fundamentals (such as an "
            "exact net profit) or a future price prediction, do not ask for "
            "clarification solely because that metric is missing; route to the "
            "closest available evidence sources (historical_market and/or "
            "financial_document for PSX symbols) so the answer can state what is "
            "unavailable. Only ask for clarification when the symbol or essential "
            "question identity truly cannot be inferred. "
            "Do not answer the financial question or invent evidence.\n\n"
            f"Question: {question}"
        )
        if isinstance(response, _ResearchInterpretation):
            return response.model_dump(mode="json")
        return _ResearchInterpretation.model_validate(response).model_dump(mode="json")

    def compose_answer(validated: dict[str, object]) -> dict[str, object]:
        return _compose_answer_from_validated_evidence(
            validated,
            synthesizer=structured_synthesizer,
        )

    retriever = document_retriever or ChromaDocumentRetriever(settings=settings)
    tools = build_research_tools(
        dataset,
        document_retriever=retriever,
        provider=provider,
    )
    tools_by_name = {tool.name: tool for tool in tools}
    return build_research_graph(
        interpreter=interpret,
        tools=tools_by_name,
        evidence_validator=validate_evidence,
        answer_generator=compose_answer,
        default_historical_period=dataset.source_period,
        known_symbols=dataset.symbols,
        max_retries=1,
        checkpointer=checkpointer or MemorySaver(),
    )


@st.cache_resource(show_spinner="Loading PSX history…")
def _load_dataset_cached(path: str) -> HistoricalDataset:
    """Load and validate the read-only CSV once per server process."""
    return load_historical_dataset(path)


@st.cache_resource(show_spinner="Preparing research tools…")
def _get_retriever_cached(vector_store_dir: str) -> ChromaDocumentRetriever:
    """Reuse one retriever, embedding model, and Chroma client per process."""
    return ChromaDocumentRetriever(settings=get_settings())


@st.cache_resource(show_spinner="Connecting research workflow…")
def _get_research_graph_cached(data_path: str, vector_store_dir: str):
    dataset = _load_dataset_cached(data_path)
    retriever = _get_retriever_cached(vector_store_dir)
    return build_configured_research_graph(dataset, document_retriever=retriever)


def _compose_answer_from_validated_evidence(
    validated: dict[str, object], *, synthesizer: object
) -> dict[str, object]:
    """Ask the model to summarize already validated evidence and filter its output."""

    original_findings = [
        item
        for item in validated.get("findings", [])
        if isinstance(item, dict)
    ]
    findings = [
        item for item in original_findings if item.get("evidence_status") == "verified"
    ]
    sources = [
        item
        for item in validated.get("source_references", [])
        if isinstance(item, dict) and isinstance(item.get("source_id"), str)
    ]
    if not findings:
        summary = (
            "The requested information is unavailable from validated sources."
            if validated.get("unavailable_items")
            else "No validated findings were available for this question."
        )
        return {
            **validated,
            "summary": summary,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    evidence = {
        "findings": findings,
        "source_references": sources,
        "coverage": validated.get("coverage", {}),
        "unavailable_items": validated.get("unavailable_items", []),
        "limitations": validated.get("limitations", []),
    }
    prompt = (
        "Write a concise professional analyst-style answer for the user's financial "
        "question using only this validated evidence. Open with a one-sentence takeaway "
        "and return at most four qualitative analysis claims. You may reuse only exact "
        "values, dates, trends, signals, reasons, and source IDs present in the evidence. "
        "Do not invent prices, percentages, dates, causes, recommendations, news, EPS, "
        "forecasts, or sources. If live market evidence is present, explain support/resistance "
        "and the rule-based signal reasons, and retain the not-financial-advice disclaimer "
        "from the evidence. "
        "Each analysis claim must cite at least two supplied source IDs that support it; "
        "if only one source ID is supplied, cite that source. If the evidence does not "
        "establish a trend, return an empty analysis list. Directly address every part "
        "of the user's question in the summary. If the question asks for an exact "
        "fundamental metric (such as exact net profit) or a future price forecast and "
        "it is absent from the validated evidence, explicitly state that the exact "
        "figure is not available and that the future price cannot be predicted; do "
        "not substitute unrelated price-trend commentary for the missing item and do "
        "not estimate it. State source gaps and limitations plainly.\n\nValidated evidence:\n"
        + json.dumps(evidence, ensure_ascii=True, separators=(",", ":"))
    )
    try:
        response = synthesizer.invoke(prompt)
        synthesis = (
            response
            if isinstance(response, _ResearchSynthesis)
            else _ResearchSynthesis.model_validate(response)
        )
    except Exception:
        return {
            **validated,
            "status": "partial",
            "findings": original_findings,
            "summary": "Validated historical facts are available, but trend analysis could not be generated.",
            "limitations": [
                *validated.get("limitations", []),
                "Model-based synthesis failed; only validated source findings are retained.",
            ],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    allowed_source_ids = {source["source_id"] for source in sources}
    evidence_numbers = {
        number
        for finding in findings
        for value in (finding.get("claim"), finding.get("value"), finding.get("period"))
        if value is not None
        for number in re.findall(r"\d+(?:\.\d+)?", str(value))
    }
    minimum_citations = 1 if len(sources) == 1 else 2
    accepted_analysis: list[dict[str, object]] = []
    for index, item in enumerate(synthesis.analysis, start=1):
        cited_ids = list(dict.fromkeys(item.source_ids))
        if (
            not item.claim.strip()
            or len(cited_ids) < minimum_citations
            or any(source_id not in allowed_source_ids for source_id in cited_ids)
            or not set(re.findall(r"\d+(?:\.\d+)?", item.claim)).issubset(evidence_numbers)
        ):
            continue
        accepted_analysis.append(
            {
                "finding_id": f"model-analysis-{index}",
                "kind": "analysis",
                "claim": item.claim,
                "value": None,
                "unit": None,
                "period": None,
                "source_ids": cited_ids,
                "calculation_definition": None,
                "evidence_status": "verified",
            }
        )

    return {
        **validated,
        "summary": synthesis.summary,
        "findings": [*original_findings, *accepted_analysis],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def main(
    provider: FinancialDataProvider | None = None,
    research_graph: object | None = None,
) -> None:
    import streamlit as st

    settings = get_settings()
    dataset = _load_dataset_cached(str(settings.psx_data_path))
    if research_graph is None:
        try:
            if provider is None:
                research_graph = _get_research_graph_cached(
                    str(settings.psx_data_path), str(settings.vector_store_dir)
                )
            else:
                research_graph = build_configured_research_graph(dataset, provider=provider)
        except Exception:
            # Missing model configuration/provider integration should not block
            # the local historical search view.
            research_graph = None

    st.set_page_config(page_title="PakFin", page_icon="📊", layout="wide")
    st.markdown("""
    <style>
    .stApp { background: #F8FAFC; color: #0F172A; }
    [data-testid="stSidebar"] { background: #F1F5F9; border-right: 1px solid #E2E8F0; }
    .pakfin-greeting { text-align:center; padding:1.2rem 0 .6rem; }
    .pakfin-wordmark { font-size:2.45rem; line-height:1.1; font-weight:750; letter-spacing:-.06em;
      background:linear-gradient(105deg,#2563EB 8%,#7C3AED 54%,#0EA5E9 95%); color:transparent;
      background-clip:text; -webkit-background-clip:text; }
    .pakfin-hello { color:#0F172A; font-weight:550; font-size:1.3rem; margin-top:1.1rem; }
    .pakfin-tagline { color:#475569; font-size:.9rem; margin-top:.28rem; }
    [data-testid="stChatMessage"] { max-width:780px; margin-left:auto; margin-right:auto; border:0; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) { justify-content:flex-end; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"] { background:#EFF6FF; border:1px solid #DBEAFE; border-radius:22px; padding:.7rem 1rem; max-width:88%; }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stChatMessageContent"] { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:20px; padding:.8rem 1.05rem; max-width:100%; box-shadow:0 2px 8px rgba(15,23,42,.025); }
    [data-testid="stChatMessage"] [data-testid="chatAvatarIcon-user"], [data-testid="stChatMessage"] [data-testid="chatAvatarIcon-assistant"] { border-radius:50%; background:#E0E7FF; }
    [data-testid="stChatInput"] { max-width:780px; margin:0 auto; }
    .stMainBlockContainer [data-testid="stHorizontalBlock"] { max-width:780px; margin-left:auto; margin-right:auto; }
    [data-testid="stChatInput"] textarea { border:1px solid #BFDBFE; border-radius:24px; background:#FFFFFF;
      box-shadow:0 6px 24px rgba(37,99,235,.08); padding:.85rem 1rem; }
    [data-testid="stChatInput"] textarea:focus { border-color:#2563EB; box-shadow:0 0 0 2px rgba(37,99,235,.12); }
    div.stButton > button { border-radius:999px; border:1px solid #E2E8F0; color:#334155; background:#FFFFFF; transition:all .18s ease; }
    div.stButton > button:hover { border-color:#7C3AED; color:#2563EB; background:linear-gradient(white,white) padding-box,linear-gradient(110deg,#2563EB,#7C3AED,#0EA5E9) border-box; }
    [data-testid="stStatusWidget"] { max-width:780px; margin:0 auto .8rem; border:1px solid #E2E8F0; border-radius:14px; }
    .pakfin-copy { border:0; border-radius:8px; background:transparent; color:#64748B; cursor:pointer; font-size:1rem; padding:.35rem .5rem; }
    .pakfin-copy:hover { color:#2563EB; background:#EFF6FF; }
    [data-testid="stChatMessage"] + div [data-testid="stHorizontalBlock"] { max-width:780px; margin:-.35rem auto .5rem; gap:.2rem; }
    h1,h2,h3,p { color:#0F172A; }
    </style>
    <div class='pakfin-greeting'><div class='pakfin-wordmark'>PakFin</div><div class='pakfin-hello'>Hello — what are we researching today?</div><div class='pakfin-tagline'>Knowledge-grounded research for PSX, gold, and markets</div></div>
    """, unsafe_allow_html=True)
    research_tab, historical_tab = st.tabs(["Chat", "Historical Price Explorer"])
    with research_tab:
        render_research_ui(st, research_graph)
    with historical_tab:
        render_historical_search(st, dataset, provider=provider)


if __name__ == "__main__":
    main()
