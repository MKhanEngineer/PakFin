# PakFin

PakFin is an early-stage, Pakistan-focused financial research assistant. It combines local Pakistan Stock Exchange (PSX) historical price data with a natural-language research workflow designed to keep claims connected to their sources.

## Project overview

PakFin provides a Streamlit interface for historical price searches and financial research questions. Its local market dataset is `data/psx_5year_data.csv` (37,181 rows, 29 PSX symbols, 2021-12-09 to 2026-12-07). The app builds a real ChromaDB RAG index over monthly PSX summaries and uses a configured chat model to run a LangGraph research workflow (Planner → Researcher/Retriever → Critic/Fact-Checker → Synthesizer).

The application can start without model credentials. AI research requires a configured model and API key. Historical price lookup uses the local dataset and does not require an OpenAI request.

## Problem PakFin aims to solve

Financial research can mix historical prices, live data, reported facts, and interpretation without making their dates or sources clear. Missing records may also be mistaken for zero values or filled with unsupported assumptions.

PakFin aims to make the source, period, coverage, and limitations of available information visible, and to avoid presenting unsupported claims or citations as facts.

## Project goals

- Make local PSX historical prices searchable by symbol and date range.
- Show actual data coverage and unobserved calendar dates without filling gaps.
- Support natural-language questions through a structured research workflow.
- Preserve source references and distinguish facts, analysis, assumptions, and unavailable information.
- Add company comparison and real financial-document research in later development.

## Current implemented features

- Read and validate the local PSX CSV, report malformed or duplicate rows, and query prices by symbol and date range.
- Display historical observations, source coverage, and unobserved calendar dates in a separate Historical prices tab.
- Accept natural-language research questions in a Financial research tab.
- Use a LangGraph workflow with specialized agent roles (Planner/Interpreter → Researcher/Retriever → Critic/Fact-Checker → Synthesizer) and state handoffs.
- Add a Critic/Reflection conditional loop: if evidence validation fails, the graph retries retrieval once (max 1 retry) before returning an unavailable/limited answer.
- Use LangChain tools for historical prices, ChromaDB monthly-summary document search, and optional external market data behind explicit boundaries.
- Validate research schemas and source IDs, reject unsupported citations, and label findings and answer limitations.
- RAG pipeline: `ingest.py` builds monthly PSX summaries from `data/psx_5year_data.csv` and stores embeddings in ChromaDB (`chroma_documents/`, collection `psx_monthly_summaries`) using `sentence-transformers/all-MiniLM-L6-v2`. `financial_document_search` uses the real `ChromaDocumentRetriever`.
- Short-term memory: LangGraph `MemorySaver` checkpointer + session `thread_id`, and Streamlit session chat history for multi-turn context in the UI.
- Long-term memory: lightweight JSON store (`data/long_term_memory.json`) for watched PSX symbols and past research findings; sidebar controls to view/save/clear.
- Observability: per-query callback trace (latency, model/tool/chain calls, tool names, agent steps, token usage when reported) shown in a collapsible “Run Trace & Observability” expander. Optional LangSmith tracing is supported via env vars (no crash when missing).
- Evaluation: `eval.py` runs real questions through the live graph + Chroma retriever and uses LLM-as-a-judge scoring (retrieval relevance, faithfulness/groundedness, answer relevance), writing `eval_results.json` and `eval_summary.md`.

The app still does not ingest full SECP/PSX PDF reports or perform OCR; the RAG corpus is monthly summaries derived from the local PSX CSV.

## How PakFin works

1. `ingest.py` reads `data/psx_5year_data.csv`, builds one monthly summary per (symbol, month), and stores embeddings in ChromaDB at `PAKFIN_VECTOR_STORE_DIR` (default `chroma_documents/`).
2. The app loads local PSX history for exact price lookup.
3. For AI research, the configured chat model returns structured routing information (Planner). LangGraph selects source tools and gathers evidence (Researcher/Retriever): historical price tool and ChromaDB `financial_document_search` (plus optional external provider boundary if configured).
4. The Critic/Fact-Checker validates findings against source references. If validation fails, the graph retries retrieval once (max 1 retry). The Synthesizer composes an answer from validated evidence only.
5. Streamlit displays the answer, session chat history (short-term memory), watched symbols/past findings (long-term JSON memory), and a Run Trace & Observability expander.

```text
Streamlit UI
  ├── Historical prices -> Local PSX CSV -> structured query
  └── Financial research -> LangGraph (MemorySaver/thread_id)
        Planner -> Researcher/Retriever -> Critic/Validator --(retry once)--> Researcher
                                         -> Synthesizer -> grounded answer
        Tools: historical_price_lookup, financial_document_search (ChromaDB), external_market_lookup (optional)
        Memory: session_state + data/long_term_memory.json
        Observability: callback trace + optional LangSmith env vars
```

## Technology stack

- **Python 3.14** — application language; `pyproject.toml` currently requires Python `>=3.14,<3.15`.
- **Streamlit** — the browser-based application and its two tabs.
- **LangChain** — structured chat-model setup and research tools.
- **LangGraph** — the single explicit workflow that routes a request through source tools and validation.
- **OpenAI integration (`langchain-openai`)** — provides the OpenAI chat-model integration when configured. The configured test model is `gpt-6-luna`.
- **Pydantic and Pydantic Settings** — validate structured research data and load environment configuration.
- **pandas** — read and query tabular PSX data.
- **pytest** — run the automated test suite; declared in the `dev` optional dependency group.
- **Spec-Kit / spec-driven development** — organize requirements, plans, task tracking, and implementation in `specs/001-financial-research/`.

## Project structure

```text
.
├── src/pakfin/
│   ├── config.py                 # Environment-based settings
│   ├── data/                     # PSX CSV loading, validation, and queries
│   ├── providers/                # External financial-data contract
│   ├── research/                 # LangGraph workflow, model factory, evidence, answers
│   ├── retrieval/                # ChromaDB retriever (monthly PSX summaries)
│   ├── tools/                    # Historical, document, and provider research tools
│   ├── ui/                       # Historical-search and research views
│   ├── memory.py                 # Long-term JSON memory (watched symbols/findings)
│   ├── observability.py          # Callback trace / run metrics
│   └── schemas.py                # Validated domain and research models
├── streamlit_app.py              # App entrypoint and configured graph assembly
├── ingest.py                     # Build ChromaDB index from PSX CSV
├── eval.py                       # Real evaluation (live graph + LLM-as-judge)
├── eval_results.json             # Raw evaluation results
├── eval_summary.md               # Evaluation summary table
├── data/psx_5year_data.csv       # Local PSX dataset (not committed)
├── tests/                        # Unit, integration, and end-to-end tests
├── .env.example                  # Safe local configuration template
└── pyproject.toml                # Python requirements and pytest configuration
```

## Installation instructions

PakFin requires Python 3.14. Clone the repository and install the runtime package from the project root:

```bash
git clone <repository-url>
cd PakFin
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

To install pytest as well for development, install the `dev` extra:

```bash
python -m pip install -e '.[dev]'
```

The local PSX dataset is not distributed with this repository. Place the dataset at the configured path, `data/psx_5year_data.csv`, or set `PAKFIN_PSX_DATA_PATH` to a local file.

## Environment configuration

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

For OpenAI-backed research, configure these values in your local `.env`:

```env
PAKFIN_CHAT_MODEL_PROVIDER=openai
PAKFIN_CHAT_MODEL=gpt-6-luna
PAKFIN_LLM_API_KEY=your_openai_api_key_here
```

Replace the placeholder locally with your own API key. Do not commit `.env` or share your key. The repository ignores `.env`; `.env.example` is a template and contains no real credentials. No OpenAI request is made just by starting the application. A valid key is needed when submitting an AI research question.

Other settings, including the PSX data paths and log level, are listed in `.env.example` and use the `PAKFIN_` prefix.

## How to run the application

From the project root, start Streamlit with:

```bash
.venv/bin/python -m streamlit run streamlit_app.py
```

Open the local URL printed by Streamlit. The Historical prices tab searches the local dataset. The Financial research tab requires the configured model settings and a valid API key to process questions; missing configuration does not prevent the app from starting.

## How to run tests

Install the `dev` extra if pytest is not already installed, then run the full suite:

```bash
.venv/bin/python -m pytest -q
```

The last verified full test suite passed **170 tests**. These automated tests use fake boundaries where live services are not needed.

## Evaluation (real run)

Real evaluation was run with `PYTHONPATH=src .venv/bin/python eval.py` against the live LangGraph + ChromaDB retriever and scored by LLM-as-a-judge (`create_chat_model()`).

Summary (from `eval_summary.md`):

| # | Question | Status | Retrieval | Faithfulness | Relevance | Latency (s) | Sources |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | What was HBL's closing price trend in January 2024 based on monthly summaries? | complete | 5 | 5 | 5 | 9.632 | 23 |
| 2 | How did ENGRO perform in March 2024? Mention opening/closing and trend. | unavailable | 1 | 5 | 2 | 2.15 | 0 |
| 3 | Compare LUCK and DGKC performance in 2023 using available monthly evidence. | complete | 2 | 2 | 1 | 12.18 | 260 |
| 4 | What happened to OGDC in the last quarter of 2023? | needs_clarification | 1 | 5 | 3 | 3.36 | 0 |
| 5 | Show MEBL monthly trend around mid-2022 and cite the evidence. | needs_clarification | 1 | 4 | 2 | 2.501 | 0 |
| 6 | What was PSO's trend in February 2022? | complete | 5 | 5 | 4 | 8.067 | 20 |
| 7 | How did UBL perform in 2021-2022 based on available summaries? | needs_clarification | 1 | 5 | 3 | 3.402 | 0 |
| 8 | What does the evidence say about EFERT in 2024? | needs_clarification | 1 | 3 | 4 | 3.157 | 0 |

- Avg Retrieval Relevance: **2.125**
- Avg Faithfulness/Groundedness: **4.25**
- Avg Answer Relevance: **3.0**
- Avg Latency: **5.556s**

## Honest limitations / future work

- The RAG corpus is monthly summaries derived from `data/psx_5year_data.csv` (not full SECP/PSX PDF reports, no OCR/document-ingestion pipeline).
- Retrieval relevance is limited by monthly-summary granularity and semantic ranking; some questions need clarification or return unavailable/partial evidence.
- External live market provider is contract-only unless configured; no live feed is wired by default.
- Token usage depends on provider/model response metadata; the UI shows “not reported” when unavailable.
- Future work: ingest real SECP/PSX filings (PDF+OCR), richer chunking/metadata, better query routing for comparisons, live market feeds, and stronger automated regression evals.

PakFin does not provide verified investment recommendations or complete real-time market information. It does not guarantee returns or provide personalized investment instructions.

## Project status

Implemented and verified: local historical price search, real ChromaDB RAG pipeline, short-term + long-term memory, multi-agent LangGraph workflow with bounded reflection, observability trace, live evaluation, and the Streamlit UI. The last verified full suite passed **170 tests**. See [`eval_summary.md`](eval_summary.md) for live evaluation results and [`history.md`](history.md) for verification notes.
