"""Lightweight long-term memory for PakFin (JSON-backed)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from pakfin.config import get_settings

DEFAULT_MEMORY_PATH = Path("data/long_term_memory.json")


def _memory_path(path: str | Path | None = None) -> Path:
    if path is not None:
        return Path(path)
    configured_path = os.getenv("PAKFIN_LONG_TERM_MEMORY_PATH")
    if configured_path:
        return Path(configured_path)
    settings = get_settings()
    data_dir = Path(settings.data_dir)
    return data_dir / "long_term_memory.json"


def _empty_store() -> dict[str, Any]:
    return {"watched_symbols": [], "past_findings": []}


def load_memory(path: str | Path | None = None) -> dict[str, Any]:
    p = _memory_path(path)
    if not p.exists():
        return _empty_store()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return _empty_store()
    if not isinstance(data, dict):
        return _empty_store()
    data.setdefault("watched_symbols", [])
    data.setdefault("past_findings", [])
    if not isinstance(data["watched_symbols"], list):
        data["watched_symbols"] = []
    if not isinstance(data["past_findings"], list):
        data["past_findings"] = []
    return data


def save_memory(data: dict[str, Any], path: str | Path | None = None) -> Path:
    p = _memory_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def get_watched_symbols(path: str | Path | None = None) -> list[str]:
    mem = load_memory(path)
    out = []
    for s in mem.get("watched_symbols", []):
        if isinstance(s, str) and s.strip():
            out.append(s.strip().upper())
    return sorted(set(out))


def set_watched_symbols(symbols: list[str], path: str | Path | None = None) -> list[str]:
    mem = load_memory(path)
    cleaned = sorted({s.strip().upper() for s in symbols if isinstance(s, str) and s.strip()})
    mem["watched_symbols"] = cleaned
    save_memory(mem, path)
    return cleaned


def add_past_finding(
    *,
    question: str,
    summary: str,
    status: str,
    symbols: list[str] | None = None,
    rendered: str | None = None,
    sources: list[str] | None = None,
    tool_names: list[str] | None = None,
    model_calls: int | None = None,
    latency_s: float | None = None,
    thread_id: str | None = None,
    finding_id: str | None = None,
    path: str | Path | None = None,
    max_items: int = 50,
) -> dict[str, Any]:
    mem = load_memory(path)
    clean_sources = [str(item) for item in (sources or []) if str(item).strip()]
    clean_tools = [str(item) for item in (tool_names or []) if str(item).strip()]
    entry = {
        "finding_id": str(finding_id) if finding_id else str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "summary": summary,
        "status": status,
        "symbols": sorted({s.strip().upper() for s in (symbols or []) if isinstance(s, str) and s.strip()}),
        "rendered": str(rendered) if rendered else summary,
        "sources": clean_sources,
        "tool_names": clean_tools,
        "model_calls": int(model_calls or 0),
        "latency_s": float(latency_s or 0.0),
        "thread_id": str(thread_id) if thread_id else None,
    }
    findings = mem.get("past_findings", [])
    findings.insert(0, entry)
    mem["past_findings"] = findings[:max_items]
    save_memory(mem, path)
    return entry


def record_feedback(
    *, question: str, feedback: str, turn_id: str, path: str | Path | None = None
) -> dict[str, Any]:
    """Persist the latest like/dislike rating for one assistant response."""
    mem = load_memory(path)
    items = mem.get("feedback", [])
    if not isinstance(items, list):
        items = []
    items = [item for item in items if not isinstance(item, dict) or item.get("turn_id") != turn_id]
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "turn_id": turn_id,
        "question": question,
        "feedback": feedback,
    }
    mem["feedback"] = [entry, *items][:100]
    save_memory(mem, path)
    return entry


def clear_memory(path: str | Path | None = None) -> dict[str, Any]:
    mem = _empty_store()
    save_memory(mem, path)
    return mem
