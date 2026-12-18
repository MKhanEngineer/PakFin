"""Lightweight observability for PakFin graph runs."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler


def _safe_name(serialized: dict[str, Any] | None, fallback: str) -> str:
    if not isinstance(serialized, dict):
        return fallback
    for key in ("name", "id", "lc"):
        val = serialized.get(key)
        if isinstance(val, str) and val:
            return val
        if isinstance(val, list) and val:
            last = val[-1]
            if isinstance(last, str) and last:
                return last
    return fallback


@dataclass
class RunTrace:
    question: str = ""
    started_at: float = field(default_factory=time.perf_counter)
    ended_at: float | None = None
    model_calls: int = 0
    tool_calls: int = 0
    chain_calls: int = 0
    agent_steps: list[str] = field(default_factory=list)
    tool_names: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    token_usage: dict[str, int] = field(default_factory=dict)

    def mark_step(self, name: str) -> None:
        if name and (not self.agent_steps or self.agent_steps[-1] != name):
            self.agent_steps.append(name)

    def add_tokens(self, usage: dict[str, Any] | None) -> None:
        if not isinstance(usage, dict):
            return
        # normalize common keys
        mapping = {
            "input_tokens": ("input_tokens", "prompt_tokens"),
            "output_tokens": ("output_tokens", "completion_tokens"),
            "total_tokens": ("total_tokens",),
        }
        for dest, keys in mapping.items():
            for k in keys:
                v = usage.get(k)
                if isinstance(v, (int, float)):
                    self.token_usage[dest] = self.token_usage.get(dest, 0) + int(v)
                    break
        # if total missing but parts exist
        if "total_tokens" not in self.token_usage:
            it = self.token_usage.get("input_tokens")
            ot = self.token_usage.get("output_tokens")
            if isinstance(it, int) and isinstance(ot, int):
                self.token_usage["total_tokens"] = it + ot

    def finish(self) -> None:
        self.ended_at = time.perf_counter()

    @property
    def latency_seconds(self) -> float:
        end = self.ended_at if self.ended_at is not None else time.perf_counter()
        return max(0.0, end - self.started_at)

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "latency_seconds": round(self.latency_seconds, 3),
            "model_calls": self.model_calls,
            "tool_calls": self.tool_calls,
            "chain_calls": self.chain_calls,
            "agent_steps": list(self.agent_steps),
            "tool_names": list(self.tool_names),
            "token_usage": dict(self.token_usage),
            "errors": list(self.errors),
        }

    def to_markdown(self) -> str:
        d = self.to_dict()
        lines = [
            f"- Latency: **{d['latency_seconds']}s**",
            f"- Model calls: **{d['model_calls']}** | Tool calls: **{d['tool_calls']}** | Chain/agent steps: **{d['chain_calls']}**",
            f"- Agent steps: {', '.join(d['agent_steps']) if d['agent_steps'] else 'n/a'}",
            f"- Tools: {', '.join(d['tool_names']) if d['tool_names'] else 'none'}",
        ]
        tu = d["token_usage"]
        if tu:
            lines.append(
                f"- Tokens: input={tu.get('input_tokens','?')} output={tu.get('output_tokens','?')} total={tu.get('total_tokens','?')}"
            )
        else:
            lines.append("- Tokens: not reported by model/provider")
        if d["errors"]:
            lines.append(f"- Errors captured: {len(d['errors'])}")
        return "\n".join(lines)


class PakFinCallbackHandler(BaseCallbackHandler):
    """Collect per-run latency, tool calls, and token usage when available."""

    def __init__(self, trace: RunTrace, progress_callback: Any | None = None) -> None:
        super().__init__()
        self.trace = trace
        self.progress_callback = progress_callback

    def _progress(self, label: str) -> None:
        if callable(self.progress_callback):
            try:
                self.progress_callback(label)
            except Exception:
                pass

    def on_chain_start(self, serialized: dict[str, Any] | None, inputs: dict[str, Any], **kwargs: Any) -> None:
        self.trace.chain_calls += 1
        self.trace.mark_step(_safe_name(serialized, "chain"))

    def on_tool_start(self, serialized: dict[str, Any] | None, input_str: str, **kwargs: Any) -> None:
        name = _safe_name(serialized, "tool")
        self.trace.tool_calls += 1
        self.trace.tool_names.append(name)
        self.trace.mark_step(f"tool:{name}")
        if name == "live_market_signal":
            self._progress("Fetching live market data (yfinance)…")
        elif name == "financial_document_search":
            self._progress("Searching PSX historical data & ChromaDB…")
        elif name == "historical_price_lookup":
            self._progress("Searching PSX historical data & ChromaDB…")
        elif name == "external_market_lookup":
            self._progress("Checking the external market source…")

    def on_llm_start(self, serialized: dict[str, Any] | None, prompts: list[str], **kwargs: Any) -> None:
        self.trace.model_calls += 1
        self.trace.mark_step(f"llm:{_safe_name(serialized, 'model')}")

    def on_chat_model_start(self, serialized: dict[str, Any] | None, messages: list[list[Any]], **kwargs: Any) -> None:
        self.trace.model_calls += 1
        self.trace.mark_step(f"llm:{_safe_name(serialized, 'chat_model')}")

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        # LangChain providers vary; try common locations.
        llm_output = getattr(response, "llm_output", None)
        if isinstance(llm_output, dict):
            self.trace.add_tokens(llm_output.get("token_usage") or llm_output.get("usage"))
        gens = getattr(response, "generations", None)
        if isinstance(gens, list):
            for gen_list in gens:
                if not isinstance(gen_list, list):
                    continue
                for gen in gen_list:
                    msg = getattr(gen, "message", None)
                    meta = getattr(msg, "usage_metadata", None)
                    if isinstance(meta, dict):
                        self.trace.add_tokens(meta)
                    ri = getattr(msg, "response_metadata", None)
                    if isinstance(ri, dict):
                        self.trace.add_tokens(ri.get("token_usage") or ri.get("usage"))

    def on_tool_error(self, error: BaseException, **kwargs: Any) -> None:
        self.trace.errors.append(f"tool_error:{type(error).__name__}")

    def on_chain_error(self, error: BaseException, **kwargs: Any) -> None:
        self.trace.errors.append(f"chain_error:{type(error).__name__}")

    def on_llm_error(self, error: BaseException, **kwargs: Any) -> None:
        self.trace.errors.append(f"llm_error:{type(error).__name__}")


def maybe_enable_langsmith() -> str | None:
    """Return LangSmith status string; never raise if not configured."""
    import os

    if not os.getenv("LANGCHAIN_API_KEY"):
        return None
    # If key exists, respect existing env; default to enabling tracing.
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ.setdefault("LANGCHAIN_PROJECT", "PakFin")
    return os.getenv("LANGCHAIN_PROJECT", "PakFin")
