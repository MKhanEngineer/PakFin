"""FastAPI backend exposing the PakFin research graph and memory endpoints."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

from pakfin.config import get_settings
from pakfin.data.csv_loader import HistoricalDataset, load_historical_dataset
from pakfin.memory import (
    add_past_finding,
    get_watched_symbols,
    load_memory,
    record_feedback,
    set_watched_symbols,
)
from pakfin.observability import PakFinCallbackHandler, RunTrace, maybe_enable_langsmith
from pakfin.research.answer import prepare_answer_for_display
from pakfin.research.graph import is_conversation_question
from pakfin.retrieval import ChromaDocumentRetriever
from streamlit_app import build_configured_research_graph

logger = logging.getLogger("pakfin.api")


@dataclass
class AppResources:
    dataset: HistoricalDataset
    retriever: ChromaDocumentRetriever
    graph: Any
    checkpointer: MemorySaver


_resources: AppResources | None = None


def _load_resources() -> AppResources:
    settings = get_settings()
    maybe_enable_langsmith()
    dataset = load_historical_dataset(str(settings.psx_data_path))
    retriever = ChromaDocumentRetriever(settings=settings)
    checkpointer = MemorySaver()
    graph = build_configured_research_graph(
        dataset,
        settings=settings,
        document_retriever=retriever,
        checkpointer=checkpointer,
    )
    # Warm the Chroma collection so the first query does not pay model load cost.
    retriever.count()
    return AppResources(
        dataset=dataset,
        retriever=retriever,
        graph=graph,
        checkpointer=checkpointer,
    )


def _get_resources() -> AppResources:
    global _resources
    if _resources is None:
        _resources = _load_resources()
    return _resources


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        _get_resources()
    except Exception:
        logger.exception("Failed to preload PakFin resources")
    yield


app = FastAPI(title="PakFin API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled API error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred. Please try again."},
    )


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    thread_id: str = Field(default="default", min_length=1)


class ChatResponse(BaseModel):
    answer: str
    status: str
    sources: list[str]
    tool_names: list[str]
    model_calls: int
    latency_s: float


class SymbolRequest(BaseModel):
    symbol: str = Field(min_length=1)


class FeedbackRequest(BaseModel):
    message_id: str = Field(min_length=1)
    question: str = ""
    rating: Literal["like", "dislike"]


def _answer_fields(answer: Any) -> dict[str, Any]:
    if hasattr(answer, "model_dump"):
        return answer.model_dump(mode="json")
    if isinstance(answer, dict):
        return answer
    return {}


def _render_answer(answer: Any) -> str:
    from pakfin.ui.views import _natural_answer

    try:
        return _natural_answer(prepare_answer_for_display(answer))
    except Exception:
        data = _answer_fields(answer)
        return str(data.get("summary") or "I couldn't find enough verified information to answer that yet.")


def _extract_sources(answer: Any) -> list[str]:
    data = _answer_fields(answer)
    refs = data.get("source_references") or []
    sources: list[str] = []
    for ref in refs:
        source_id = ref.get("source_id") if isinstance(ref, dict) else getattr(ref, "source_id", None)
        if isinstance(source_id, str) and source_id and source_id not in sources:
            sources.append(source_id)
    return sources


def _extract_symbols(answer: Any) -> list[str]:
    symbols: list[str] = []
    for source_id in _extract_sources(answer):
        parts = source_id.split(":")
        if len(parts) >= 3 and parts[0].startswith("psx_monthly"):
            symbol = parts[1].strip().upper()
            if symbol and symbol not in symbols:
                symbols.append(symbol)
    return symbols


def _looks_like_test_memory(payload: dict[str, Any]) -> bool:
    text = " ".join(str(payload.get(key, "")) for key in ("question", "summary", "status", "symbols")).lower()
    return any(token in text for token in ("abc", "test", "fixture", "unit-test", "unit test"))


@app.get("/api/health")
def health() -> dict[str, Any]:
    resources = _get_resources()
    return {
        "status": "ok",
        "symbols_count": len(resources.dataset.symbols),
        "vector_count": resources.retriever.count(),
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="question must not be empty")

    try:
        resources = _get_resources()
    except Exception:
        logger.exception("Failed to load PakFin resources for chat request")
        raise HTTPException(
            status_code=503,
            detail="The research service is currently unavailable. Please try again shortly.",
        )

    trace = RunTrace(question=question)
    callbacks = [PakFinCallbackHandler(trace)]
    config = {"configurable": {"thread_id": request.thread_id}, "callbacks": callbacks}
    try:
        result = resources.graph.invoke({"question": question}, config=config)
    except TimeoutError:
        trace.finish()
        logger.exception("Research graph invocation timed out")
        raise HTTPException(
            status_code=504,
            detail="The research workflow timed out while contacting an external provider. Please try again.",
        )
    except Exception:
        trace.finish()
        logger.exception("Research graph invocation failed")
        raise HTTPException(status_code=500, detail="The research workflow is unavailable.")
    trace.finish()

    answer = result.get("answer") if isinstance(result, dict) else None
    if answer is None:
        raise HTTPException(status_code=500, detail="The research workflow returned no structured answer.")

    answer_data = _answer_fields(answer)
    status_value = answer_data.get("status")
    if hasattr(status_value, "value"):
        status_value = status_value.value
    status = str(status_value or "unknown")
    summary = str(answer_data.get("summary") or "")
    sources = _extract_sources(answer)
    rendered = _render_answer(answer)
    trace_dict = trace.to_dict()

    try:
        if status.lower() in {"complete", "partial"}:
            memory_payload = {
                "question": question,
                "summary": summary,
                "status": status,
                "symbols": _extract_symbols(answer),
            }
            if not _looks_like_test_memory(memory_payload) and not is_conversation_question(question):
                add_past_finding(
                    question=question,
                    summary=summary,
                    status=status,
                    symbols=memory_payload["symbols"],
                    rendered=rendered,
                    sources=sources,
                    tool_names=list(trace_dict.get("tool_names") or []),
                    model_calls=int(trace_dict.get("model_calls") or 0),
                    latency_s=round(float(trace_dict.get("latency_seconds") or 0.0), 3),
                    thread_id=request.thread_id,
                )
    except Exception:
        logger.exception("Failed to persist long-term memory finding")

    return ChatResponse(
        answer=rendered,
        status=status,
        sources=sources,
        tool_names=list(trace_dict.get("tool_names") or []),
        model_calls=int(trace_dict.get("model_calls") or 0),
        latency_s=round(float(trace_dict.get("latency_seconds") or 0.0), 3),
    )


def _saved_finding(entry: Any, index: int = 0) -> dict[str, Any] | None:
    if not isinstance(entry, dict):
        return None
    timestamp = entry.get("timestamp")
    finding_id = entry.get("finding_id") or timestamp or f"finding-{index}"
    summary = str(entry.get("summary") or "")
    rendered = entry.get("rendered")
    return {
        **entry,
        "finding_id": str(finding_id),
        "question": str(entry.get("question") or ""),
        "summary": summary,
        "rendered": str(rendered) if rendered else summary,
        "status": str(entry.get("status") or ""),
        "symbols": list(entry.get("symbols") or []),
        "sources": list(entry.get("sources") or []),
        "tool_names": list(entry.get("tool_names") or []),
        "model_calls": int(entry.get("model_calls") or 0),
        "latency_s": float(entry.get("latency_s") or 0.0),
        "thread_id": entry.get("thread_id"),
    }


@app.get("/api/memory")
def memory() -> dict[str, Any]:
    data = load_memory()
    findings = data.get("past_findings", [])
    saved = [
        item
        for item in (
            _saved_finding(entry, index)
            for index, entry in enumerate(findings if isinstance(findings, list) else [])
        )
        if item is not None
    ]
    return {
        "watched_symbols": get_watched_symbols(),
        "past_findings": saved[:10],
    }


@app.get("/api/memory/findings/{finding_id:path}")
def saved_finding(finding_id: str) -> dict[str, Any]:
    data = load_memory()
    findings = data.get("past_findings", [])
    for index, entry in enumerate(findings if isinstance(findings, list) else []):
        item = _saved_finding(entry, index)
        if item is None:
            continue
        if item.get("finding_id") == finding_id or item.get("timestamp") == finding_id:
            return {"finding": item}
    raise HTTPException(status_code=404, detail="Saved finding not found")


@app.post("/api/memory/symbols")
def add_symbol(request: SymbolRequest) -> dict[str, Any]:
    symbol = request.symbol.strip().upper()
    if not symbol:
        raise HTTPException(status_code=422, detail="symbol must not be empty")
    watched = get_watched_symbols()
    if symbol not in watched:
        watched = set_watched_symbols([*watched, symbol])
    return {"watched_symbols": watched}


@app.delete("/api/memory/symbols/{symbol}")
def remove_symbol(symbol: str) -> dict[str, Any]:
    target = symbol.strip().upper()
    watched = [item for item in get_watched_symbols() if item != target]
    return {"watched_symbols": set_watched_symbols(watched)}


@app.post("/api/memory/feedback")
def feedback(request: FeedbackRequest) -> dict[str, Any]:
    entry = record_feedback(
        question=request.question,
        feedback=request.rating,
        turn_id=request.message_id,
    )
    return {"status": "ok", "feedback": entry}
