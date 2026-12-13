# Implementation Plan: PakFin Financial Research Assistant

**Branch**: `001-financial-research` | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-financial-research/spec.md`

## Summary

Deliver a single-user, browser-based research MVP over protected local PSX price history and a separately managed financial-document corpus. Use pandas-backed structured queries and deterministic calculation functions for all market numbers. Implement document-only RAG through LangChain and a local persistent Chroma store in the document-research story; US2 defines and tests a fakeable retriever boundary only. A single explicit LangGraph workflow routes requests to structured tools, document retrieval, and an optional configured financial-data provider, validates evidence, then prepares a cited answer. Use Streamlit for the UI and defer FastAPI until another client or service boundary is needed. Preserve provenance and timestamps from every source through the displayed answer.

The existing `download_psx.py` currently writes directly to `data/psx_5year_data.csv`; this conflicts with the constitution. Before any refresh workflow is run, implementation must change it to write to a staging/versioned output and validate that output without modifying either protected CSV. Existing `ingest.py` embeds monthly market summaries; that vector path must not be used for numeric price research. Document ingestion will use a distinct Chroma collection/directory and only index financial documents.

## Technical Context

**Language/Version**: Python 3.14 is present in the current virtual environment; confirm dependency compatibility and pin a supported Python range in the new project manifest before implementation.

**Primary Dependencies**: pandas for structured loading and calculations; Pydantic for request, finding, and answer validation; LangChain and LangGraph for controlled tools and one explicit research workflow; `langchain-openai` for the initial OpenAI chat-model integration; Streamlit for the initial browser UI; pytest for unit and integration tests. Chroma and document parsing/embedding integrations are used only when the later document-retrieval story is implemented. A real financial-data-provider SDK is not required for US2.

**Storage**: Read-only source CSVs in `data/`; refresh downloads written to a separate staging/versioned directory; financial documents in a separate local document directory; Chroma local persistence for document chunks and citation metadata. No relational database is needed for the inspected MVP data size.

**Testing**: pytest unit tests with synthetic fixtures; integration and end-to-end tests using fake model, document-retriever, and financial-provider boundaries. No test requires a live OpenAI or financial-provider request. Include sentinel-secret checks for logs and captured test output, source/citation validation, deterministic numerical results, graceful missing-service behavior, and protected-file hashes. `pyproject.toml` currently declares the foundation dependencies only; feature dependencies must be declared and installed in a clean supported environment. T010 remains unchecked until a clean-environment development-dependency installation and setup verification succeed.

**Target Platform**: Local or single-host Linux Python process accessed through a browser. Design modules independently of Streamlit so a future API can reuse them.

**Project Type**: Single Python web application with a Streamlit UI and local data/retrieval services.

**Performance Goals**: Meet the spec's first-release targets: 95% of local historical queries show initial results within 5 seconds; 95% of document/external-source requests return sourced results or a clear failure within 30 seconds in the agreed evaluation environment.

**Constraints**: Read the two named PSX CSV files without mutating them; no vector retrieval for numerical market queries; no financial claim without traceable evidence or an explicit unverified label; no production financial-data provider or credentials are guaranteed; no report documents were found in the repository. OpenAI is the initial LLM provider, accessed through `langchain-openai`, while the model identifier remains configurable. The OpenAI key is read only from `PAKFIN_LLM_API_KEY`, passed to the client explicitly, and never logged, included in prompts, or printed by tests. LLM and financial-data-provider credentials are separate. For US2, document retrieval and external financial data are injectable interfaces tested with fakes; no real RAG or external market-data capability is claimed until those components are implemented/configured. Limit the MVP to one Streamlit process and one LangGraph workflow.

**Scale/Scope**: 37,181 rows × 7 columns, 29 symbols, approximately 3 MB per inspected CSV, with observed dates 2021-12-09 through 2026-12-07. One single-host Streamlit deployment for a small initial user cohort; no collaboration, portfolio management, order placement, or multi-host scaling requirement in the initial release.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Financial accuracy and traceability — PASS**: Structure every finding with source identity, observation/publication/retrieval time, evidence kind, and optional calculation basis. Answer composition may use only validated findings and must expose citations.
- **No fabricated information — PASS**: Unknown or unsupported fields remain unavailable; model output cannot create numeric records or citations. Validate citation IDs against retrieved findings before display.
- **PSX dataset preservation — PASS**: The CSVs are read-only inputs. The downloader writes validated refreshes to separate timestamped staging files and never promotes over either protected source. Tests use fixtures and compare protected-file hashes.
- **Required technology — PASS**: Python, LangChain, and LangGraph are used for their constitution-defined roles. `langchain-openai` supplies the selected OpenAI chat integration; Streamlit, pandas, Pydantic, and pytest support the MVP.
- **RAG and numerical separation — PASS**: Real RAG is reserved for financial-document retrieval after its implementation. For US2, the document retriever is an interface/fake only. Historical prices and numerical calculations use structured dataframe queries and deterministic Python functions.
- **External information and freshness — PASS**: A provider-independent adapter is optional. When configured, it is called for missing/outdated requested information; validated results carry provider and retrieval time. Without a provider, the workflow reports unavailable data.
- **Modular, secure, testable, spec-driven delivery — PASS**: Separate data, retrieval, provider, tool, graph, and UI modules. Secrets come from environment variables; tests cover numerical correctness, citation metadata, integration failures, and immutability. Implementation follows this approved spec and plan.

No constitution exception or complexity justification is required.

### Post-design Constitution Re-check

- Financial source and timestamp metadata remain part of every evidence path; unsupported claims remain blocked from answer composition.
- The original CSVs remain read-only; refreshes use validated staging files and tests compare their hashes.
- The US2 research graph validates source identities, dates, evidence status, units, completeness, and conflicts before answer generation; numerical calculations remain in Python/Pandas.
- OpenAI is integrated through LangChain with the key read from `PAKFIN_LLM_API_KEY`; the key is passed to the client explicitly and is excluded from prompts, logs, and test output.
- Fake retriever/provider/model boundaries allow US2 tests without claiming real RAG or requiring a production financial-data provider.
- **T010 remains an open blocking prerequisite** until clean-environment installation of development dependencies and setup verification are complete.
- **Post-design gate: PASS**. No unresolved constitution conflict or justified exception remains.

## Project Structure

### Documentation (this feature)

```text
specs/001-financial-research/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── research-request-answer.md
│   └── financial-data-provider.md
└── tasks.md                 # Created by $speckit-tasks, not by this plan
```

### Source Code (repository root)

```text
pyproject.toml               # Runtime/dev dependencies and supported Python range
streamlit_app.py             # Streamlit entrypoint and presentation only
src/pakfin/
├── config.py                # Environment-based settings and secret references
├── schemas.py               # Validated request, source, finding, and answer data
├── data/
│   ├── csv_loader.py        # Read-only load, schema checks, normalization
│   ├── validation.py        # Row quality and duplicate/conflict checks
│   └── market_queries.py    # Structured date/symbol filters and gap reporting
├── tools/
│   ├── prices.py            # Reusable historical price functions
│   ├── metrics.py           # Deterministic comparison calculations
│   └── external_data.py     # Provider-independent external-data boundary
├── retrieval/
│   ├── document_ingest.py   # Document parsing/chunking and metadata
│   └── document_search.py   # Document-only Chroma retrieval
├── providers/
│   └── financial_data.py    # Provider protocol and configured adapter(s)
├── research/
│   ├── graph.py             # One LangGraph request-routing workflow
│   ├── interfaces.py        # Typed fakeable document-retriever boundary for US2
│   ├── evidence.py          # Finding/source validation and citations
│   └── answer.py            # Evidence-grounded answer/report formatting
└── ui/
    └── views.py             # UI rendering helpers

data/
├── psx_5year_data.csv                    # Existing protected input; read-only
├── psx_5year_data_original_backup.csv    # Existing protected backup; read-only
└── refresh/                              # New staged/versioned downloads only
financial_documents/                      # Separate source document collection
chroma_documents/                         # Local persistent document index; add to .gitignore

tests/
├── fixtures/                              # Small synthetic CSV/document examples
├── unit/
└── integration/
```

**Structure Decision**: Use one Python application/package with a Streamlit entrypoint and transport-independent domain services. This supports the single-user MVP without a separate frontend/backend deployment. Add FastAPI only if a second client, public service API, or independently deployed backend becomes a confirmed requirement. Keep market CSVs, staged refreshes, financial source documents, and the document index in distinct paths. Never route stock-price data through the document index.

### US2 Research Workflow and Answer Contract

US2 uses one LangGraph workflow with typed request and response state. The Streamlit entrypoint submits the user's original question. A configurable OpenAI chat model, initialized through LangChain's `langchain-openai` integration, may interpret intent and propose symbols, dates, or information needs. It cannot directly read or edit the PSX CSVs, invent tool results, or perform financial arithmetic. Ambiguous company identity, dates, or metric meaning produces a clarification response before a definitive claim is made.

LangChain tools provide controlled, schema-validated access to the existing Python/Pandas market-query functions and to injected document-retriever and external-provider interfaces. Local PSX history remains the primary historical source. For US2, the document and provider interfaces are protocols/fakeable boundaries only: tests use fake implementations, no production financial-data API is selected, and no real document RAG capability is claimed before document ingestion and retrieval are implemented.

The document-retriever protocol accepts a question plus any resolved issuer/period filters and returns zero or more evidence records shaped like `Document Chunk` plus its parent document citation metadata. The provider-neutral market-data protocol accepts resolved symbols, requested metrics, and an optional period/current-data requirement, and returns typed `External Market Result` values or an explicit unavailable/failure result. Both interfaces preserve stable source identity and timestamps. US2 fake implementations exercise these contracts; US4 will supply the actual document ingestion/retriever implementation, and a production market provider remains separately selectable.

The workflow follows explicit nodes: interpret request; route sources; invoke only the required local-price, fakeable document, or optional-provider tool; validate candidate evidence; generate the answer; validate the final answer. A clarification branch stops before source queries when identity or request meaning is ambiguous. The workflow gathers tool results into candidate findings and source references, then validates source identity, evidence status, dates/coverage, units, completeness, and conflicts **before** answer generation. The OpenAI model receives only the validated evidence needed to explain the answer. A final answer validator checks all finding/source links and rejects unsupported citation IDs or quantitative claims that cannot be tied to validated findings/calculations. Missing or conflicting evidence is represented as unavailable items or limitations; a valid local answer remains available if an optional boundary fails. Historical and provider-supplied live information are labeled separately.

Use one canonical Pydantic `ResearchAnswer` contract, aligned with `data-model.md` and `contracts/research-request-answer.md`, with: `request_id`, `status` (`complete`, `partial`, `needs_clarification`, `unavailable`), `summary`, typed `findings`, validated `source_references`, `coverage`, `unavailable_items`, `limitations`, `generated_at`, and `data_classification` (`historical`, `live`, `mixed`). Each factual finding must resolve to one or more validated source references. Unavailable facts and disclosed assumptions are the only findings allowed without source IDs. Coverage records the requested/returned periods and known absent observations or source gaps; it does not infer trading sessions without a reliable PSX calendar.

The OpenAI integration uses `PAKFIN_CHAT_MODEL_PROVIDER=openai`, a configurable `PAKFIN_CHAT_MODEL`, and `PAKFIN_LLM_API_KEY`. The factory passes the secret directly to the OpenAI chat client rather than copying it into prompts or logs. A missing model or key produces a safe configuration/unavailable outcome. Tests inject fake chat models and never call the paid OpenAI API. `PAKFIN_FINANCIAL_DATA_PROVIDER` and `PAKFIN_FINANCIAL_DATA_API_KEY` remain separate optional settings; US2 tests inject a fake provider and do not require either setting.

### US2 Dependency and Test Scope

Declare `langchain`, `langgraph`, `langchain-openai`, and `streamlit` as direct project dependencies for the selected US2 roles; retain pandas and the existing Pydantic settings foundation. The OpenAI integration brings its provider client dependency; only add a separate direct `openai` dependency if PakFin imports that SDK outside LangChain. No production financial provider, Chroma, document parser, or embedding package is needed for US2's fake boundaries. Add bounded, compatible constraints and verify installation in a clean supported environment before declaring the environment complete.

Test the schema and canonical answer enums/fields; evidence-source resolution and conflict handling; tool input validation; model factory configuration/missing-key behavior and credential redaction; graph routing with fake market, document, and provider services; answer validation against unsupported citations/numbers; UI status/source/date/unavailable rendering; and an end-to-end fixture question with a fake model. Keep numerical calculations in Python/Pandas and assert the original CSV files remain unchanged. Tests must not depend on network access or real credentials.

**Prerequisite gate**: The task plan identifies Foundation as blocking for every user story. T010 remains unchecked until its test, pytest discovery, documented run command, and clean-environment development dependency installation have all been verified. Do not mark T010 complete based only on tests run with system-level pytest or an existing shared environment.

## MVP and Future Scope

**MVP**

- Load and validate the two existing CSV inputs read-only; filter by symbol/date; report coverage and absent observations.
- Calculate supported price/volume comparisons deterministically and provide tables/charts with explicit dates and definitions.
- Ingest financial reports when a document corpus is supplied; retain title, issuer, publication date, document identity, and page/section provenance in Chroma metadata.
- Use one LangGraph workflow with a small set of explicit nodes: interpret request, route to structured query/document retrieval/configured provider, validate findings, and compose response.
- Use LangChain for model, tool, and retriever integrations. Require citations to refer to validated evidence IDs.
- Provide a Streamlit interface for question entry, answers, source inspection, comparison tables/charts, and unavailability messages.
- Add an optional provider adapter boundary with timeouts, bounded retry/rate-limit handling, response validation, source timestamps, and a graceful no-provider path. Do not promise live data until an actual provider is selected and configured.
- Add unit and integration tests, environment-based secrets, structured operational logging with secret redaction, and an immutable-source-data check.

**Future Improvements**

- Add FastAPI when an independent API consumer or deployment boundary is needed.
- Move Chroma or structured storage to a managed/shared database only when multi-user, scale, backup, or availability requirements justify it; consider PostgreSQL with pgvector if structured and vector data need shared SQL lifecycle.
- Add more financial document formats/languages, OCR, multilingual embeddings, and a maintained PSX trading calendar after source availability and evaluation needs are known.
- Add more provider adapters, provider health/freshness policies, background refresh, and scheduled ingestion after provider reliability and licensing are assessed.
- Add authentication, user workspaces, persistent report history, portfolio analysis, forecasting, or investment workflows only through a future specification.

## Complexity Tracking

No constitution violations or unnecessary projects are introduced. FastAPI, SQL databases, distributed workers, multi-agent delegation, hosted vector infrastructure, and portfolio/trading features are intentionally excluded from the MVP because no current scale or product need requires them.
