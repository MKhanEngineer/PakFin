"""Run real PakFin evaluation against live graph + ChromaDB retriever.

Scores each answer with LLM-as-a-judge (same configured chat model) on:
- Retrieval Relevance
- Faithfulness / Groundedness
- Answer Relevance

Outputs:
- eval_results.json (raw per-question results)
- eval_summary.md (summary table)
"""

from __future__ import annotations

import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from pakfin.config import get_settings
from pakfin.data.csv_loader import load_historical_dataset
from pakfin.observability import PakFinCallbackHandler, RunTrace
from pakfin.research.answer import format_research_answer, prepare_answer_for_display
from pakfin.research.model_factory import create_chat_model
from pakfin.retrieval import ChromaDocumentRetriever
from streamlit_app import build_configured_research_graph


class JudgeScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retrieval_relevance: int = Field(ge=1, le=5)
    faithfulness: int = Field(ge=1, le=5)
    answer_relevance: int = Field(ge=1, le=5)
    rationale: str


EVAL_QUESTIONS = [
    "What was HBL's closing price trend in January 2024 based on monthly summaries?",
    "How did ENGRO perform in March 2024? Mention opening/closing and trend.",
    "Compare LUCK and DGKC performance in 2023 using available monthly evidence.",
    "What happened to OGDC in the last quarter of 2023?",
    "Show MEBL monthly trend around mid-2022 and cite the evidence.",
    "What was PSO's trend in February 2022?",
    "How did UBL perform in 2021-2022 based on available summaries?",
    "What does the evidence say about EFERT in 2024?",
]


def _score_answer(judge: Any, *, question: str, answer: dict[str, Any], rendered: str) -> dict[str, Any]:
    prompt = (
        "You are a strict evaluator for a financial RAG system. "
        "Score the answer from 1-5 (integers) using ONLY the provided answer JSON and rendered answer. "
        "Rubric:\n"
        "- retrieval_relevance: were retrieved/evidence items relevant to the question?\n"
        "- faithfulness: is the answer grounded in cited evidence without unsupported claims?\n"
        "- answer_relevance: does it directly answer the question?\n"
        "Return JSON with retrieval_relevance, faithfulness, answer_relevance, rationale.\n\n"
        f"Question:\n{question}\n\n"
        f"Answer JSON:\n{json.dumps(answer, ensure_ascii=False)[:12000]}\n\n"
        f"Rendered Answer:\n{rendered[:8000]}"
    )
    result = judge.invoke(prompt)
    if isinstance(result, JudgeScore):
        return result.model_dump()
    return JudgeScore.model_validate(result).model_dump()


def main() -> int:
    settings = get_settings()
    dataset = load_historical_dataset(settings.psx_data_path)
    retriever = ChromaDocumentRetriever(settings=settings)
    graph = build_configured_research_graph(dataset, settings=settings, document_retriever=retriever)
    judge_model = create_chat_model(settings=settings)
    judge = judge_model.with_structured_output(JudgeScore)

    rows: list[dict[str, Any]] = []
    for i, question in enumerate(EVAL_QUESTIONS, start=1):
        trace = RunTrace(question=question)
        cb = PakFinCallbackHandler(trace)
        started = time.perf_counter()
        error = None
        answer_payload: dict[str, Any] | None = None
        rendered = ""
        try:
            result = graph.invoke(
                {"question": question},
                config={"configurable": {"thread_id": f"eval-{i}"}, "callbacks": [cb]},
            )
            answer = result.get("answer") if isinstance(result, dict) else None
            if not isinstance(answer, dict):
                raise RuntimeError("Graph returned no answer payload")
            display = prepare_answer_for_display(answer)
            answer_payload = display.model_dump(mode="json")
            rendered = format_research_answer(display)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        trace.finish()
        latency = round(time.perf_counter() - started, 3)

        score = None
        if answer_payload is not None:
            try:
                score = _score_answer(judge, question=question, answer=answer_payload, rendered=rendered)
            except Exception as exc:
                error = (error + " | " if error else "") + f"judge_error:{type(exc).__name__}:{exc}"

        rows.append(
            {
                "id": i,
                "question": question,
                "latency_seconds": latency,
                "status": (answer_payload or {}).get("status"),
                "answer_summary": (answer_payload or {}).get("summary"),
                "source_count": len((answer_payload or {}).get("source_references", [])),
                "finding_count": len((answer_payload or {}).get("findings", [])),
                "trace": trace.to_dict(),
                "score": score,
                "error": error,
            }
        )
        print(f"[{i}/{len(EVAL_QUESTIONS)}] status={rows[-1]['status']} latency={latency}s score={score}")

    scored = [r["score"] for r in rows if isinstance(r.get("score"), dict)]
    def avg(key: str) -> float | None:
        vals = [s[key] for s in scored if isinstance(s.get(key), (int, float))]
        return round(statistics.mean(vals), 3) if vals else None

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "question_count": len(rows),
        "scored_count": len(scored),
        "avg_retrieval_relevance": avg("retrieval_relevance"),
        "avg_faithfulness": avg("faithfulness"),
        "avg_answer_relevance": avg("answer_relevance"),
        "avg_latency_seconds": round(statistics.mean([r["latency_seconds"] for r in rows]), 3) if rows else None,
    }

    out_json = Path("eval_results.json")
    out_md = Path("eval_summary.md")
    out_json.write_text(json.dumps({"summary": summary, "results": rows}, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        "# PakFin Evaluation Summary",
        "",
        f"- Generated: {summary['generated_at']}",
        f"- Questions: {summary['question_count']}",
        f"- Scored: {summary['scored_count']}",
        f"- Avg Retrieval Relevance: {summary['avg_retrieval_relevance']}",
        f"- Avg Faithfulness/Groundedness: {summary['avg_faithfulness']}",
        f"- Avg Answer Relevance: {summary['avg_answer_relevance']}",
        f"- Avg Latency (s): {summary['avg_latency_seconds']}",
        "",
        "| # | Question | Status | Retrieval | Faithfulness | Relevance | Latency (s) | Sources |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        s = r.get("score") or {}
        q = r["question"].replace("|", " ")
        md_lines.append(
            f"| {r['id']} | {q} | {r.get('status') or 'error'} | {s.get('retrieval_relevance','')} | {s.get('faithfulness','')} | {s.get('answer_relevance','')} | {r['latency_seconds']} | {r.get('source_count',0)} |"
        )
    if not scored:
        md_lines += ["", "> No scores were produced. See `eval_results.json` for errors."]
    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(json.dumps(summary, indent=2))
    print(f"Wrote {out_json} and {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
