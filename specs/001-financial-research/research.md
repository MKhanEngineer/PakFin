# Research: PakFin Financial Research Assistant

**Date**: 2026-12-11

## Decisions

### 1. Structured historical data: pandas over a database

- **Decision**: Use pandas to load, validate, filter, group, and calculate over the existing CSV datasets. Keep the original CSVs as read-only source inputs. Write any future downloads to a separate staging/versioned location, validate them, and require an explicit reviewed migration to change the canonical input.
- **Rationale**: The inspected data is only 37,181 rows × 7 columns and approximately 3 MB per file, with 29 symbols. The existing code already uses pandas. An additional database would add schema and lifecycle work without a current performance or persistence requirement.
- **Alternatives considered**: SQLite for indexed/multi-table persistence; Polars for larger or profiling-proven workloads. Neither is needed for the current data volume. Reconsider if measured query performance or data relationships require it.
- **Implementation risk**: `download_psx.py` writes to `data/psx_5year_data.csv` directly, and pandas CSV output in write mode truncates an existing target. Do not run the current refresh behavior; first change the workflow to stage outputs and verify source hashes.
- **References**: [pandas `read_csv`](https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.read_csv.html), [pandas `to_csv`](https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.to_csv.html), [Python `sqlite3`](https://docs.python.org/3/library/sqlite3.html), [Polars lazy API](https://docs.pola.rs/user-guide/lazy/using/).

### 2. Document RAG vector store: local persistent Chroma

- **Decision**: Use Chroma with local persistence for financial-document chunks only. Keep each chunk's document ID/title, issuer, publication date, page/section, chunk ID, and source path/reference as metadata. Use metadata filters when a query supplies company or period context.
- **Rationale**: Chroma supports persisted document content, embeddings, and metadata filtering; the project already has `langchain_chroma` and an existing local `chroma_db` ignore rule. Local persistence avoids an external database service for a single-user MVP.
- **Alternatives considered**: FAISS is lightweight but would require more surrounding metadata/source filtering work. PostgreSQL with pgvector or hosted vector services add operations and credentials that are not justified at this scale; revisit for shared production use.
- **Boundary**: Existing `ingest.py` vectorizes monthly summaries from OHLCV data. Numeric stock research must bypass vector search and use structured queries. Build a separate document collection/path and do not overwrite the existing index as an incidental side effect.
- **Dependency**: No financial report documents were identified. RAG ingestion/retrieval can be built and tested with fixtures, but useful results require a real document corpus to be supplied.
- **References**: [Chroma overview](https://docs.trychroma.com/docs/overview/introduction), [LangChain Chroma reference](https://reference.langchain.com/python/langchain-chroma/vectorstores/Chroma).

### 3. Orchestration: one explicit LangGraph workflow

- **Decision**: Use one graph with a typed request/finding state and explicit nodes for request interpretation, source routing, deterministic tool/retrieval/provider calls, evidence validation, and answer composition. Use conditional edges only to select required sources. Avoid separate autonomous agents for each source.
- **Rationale**: PakFin needs source routing and deterministic steps mixed with model-driven interpretation, while financial answers need inspectable control flow and explicit validation. A single-user MVP does not need multi-agent complexity.
- **LangChain role**: Use LangChain integrations for chat models, tools, document loaders/splitters, and retrievers. Use LangGraph for workflow state and orchestration rather than duplicating agent loops.
- **References**: [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview), [LangChain learning guides](https://docs.langchain.com/oss/python/learn).

### 4. User interface and service boundary: Streamlit first, no FastAPI in MVP

- **Decision**: Use a Streamlit browser UI that calls framework-independent Python service functions directly. Keep UI code thin and keep request/answer schemas independent of Streamlit.
- **Rationale**: Streamlit runs the Python app server and browser client in one application and supports tables, charts, forms, caching, and session state. This meets the initial single-user product need with one deployable process.
- **Alternatives considered**: FastAPI would add an independent API service and request/response transport to operate and test. Defer it until a second client or independently deployed service is required. The domain/service boundary is designed so FastAPI can be added later without moving financial logic into the UI.
- **Operational note**: Streamlit reruns scripts on interaction; cache only safe, repeatable data/resource loads and do not share mutable per-user request state globally.
- **References**: [Streamlit client-server architecture](https://docs.streamlit.io/develop/concepts/architecture/architecture), [Streamlit app model](https://docs.streamlit.io/get-started/fundamentals/summary), [Streamlit best practices](https://docs.streamlit.io/develop/concepts/design/best-practices), [FastAPI features](https://fastapi.tiangolo.com/features/).

### 5. Numerical analysis: deterministic Python/pandas functions

- **Decision**: Implement reusable functions for price lookup, period coverage, missing-record reporting, company alignment, and named comparison metrics. Validate symbols, dates, columns, and numeric values before calculation. Report calculation inputs, definition, period, units, and rounding.
- **Rationale**: Structured deterministic calculations are auditable and meet the constitution. RAG is unsuitable for exact market records and numerical calculations.
- **Alternatives considered**: An LLM-generated calculation or vector retrieval of precomputed monthly summaries is rejected for exact figures because neither provides a reliable query/calculation contract. No SQL engine is needed at current scale.
- **References**: [pandas CSV reading](https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.read_csv.html), [pandas CSV writing](https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.to_csv.html).

### 6. Optional external financial data: provider-independent adapter

- **Decision**: Define a provider protocol returning validated typed observations with provider identity, requested/observed period, retrieval timestamp, units/currency where relevant, and freshness metadata. Call it only when the user asks for current information or local coverage is insufficient/outdated and a provider is configured. Keep individual provider credentials/configuration in environment variables.
- **Rationale**: The spec makes external data optional and there is no approved provider or credential in the repository. The adapter keeps provider selection replaceable and supports local-only operation.
- **Alternatives considered**: Selecting a specific vendor now would make an unsupported assumption about service terms, PSX coverage, data latency, or credentials. Existing downloader references PSX and Yahoo Finance sources, but it does not establish a supported production contract.
- **Error handling**: Set connection/read timeouts; use bounded retries for transient errors and respect provider rate-limit instructions; validate schema, symbol, currency, timestamps, and requested period; never retry indefinitely; return a typed unavailable/error result that preserves valid local results.
- **Open integration dependency**: Select and approve a provider, its permitted use, live/historical semantics, and credentials before enabling the adapter in a deployed environment.

### 7. RAG document processing

- **Decision**: Ingest documents from a dedicated local document collection. Preserve source identity and publication metadata from the source; chunk on document structure/page boundaries when available; store original page/section references on each chunk. Retrieval returns chunks and metadata, never only generated summaries.
- **Rationale**: Citation quality depends on retaining exact locations. No real documents were found, so loader choice and supported file formats should remain minimal until the initial corpus is provided.
- **Default scope**: English documents and text-based PDFs/HTML/text with page/section metadata where available. Treat OCR, Urdu retrieval, spreadsheet parsing, and unsupported formats as future work unless the supplied corpus requires them.
- **Risk**: The currently installed `all-MiniLM-L6-v2` embedding model in `ingest.py` was selected for market summaries, not validated against the eventual financial-document corpus. Evaluate retrieval quality on real documents before fixing an embedding model.

### 8. Testing and dependency management

- **Decision**: Use pytest for unit and integration tests. Unit-test parser/validator functions, query boundaries, metric definitions, evidence IDs/citations, and API response validation. Integration-test the graph with fake tools/providers and temporary CSV/document/index fixtures. Compare SHA-256 hashes of protected source files before/after read-only workflows; mutation tests must operate on temporary copies only.
- **Rationale**: These tests directly exercise numerical correctness, evidence provenance, graceful failure, and the constitution's immutability rule.
- **Repository gap**: There is no `pyproject.toml`, requirements file, test directory, or app entrypoint. `streamlit`, `pytest`, and `fastapi` are not installed in the current virtual environment; FastAPI is deferred. Add a reproducible project manifest and supported Python range before app implementation. Current installed packages include pandas, LangChain, LangChain Chroma/Hugging Face integrations, ChromaDB, and LangGraph.
- **References**: [pytest temporary directories](https://docs.pytest.org/en/stable/how-to/tmp_path.html), [pytest parametrization](https://docs.pytest.org/en/stable/example/parametrize.html).

## Integration Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Current downloader overwrites the protected primary CSV | Loss of downloaded baseline and constitution violation | Disable refresh until it writes a new version under `data/refresh/`; validate staged data and require reviewed promotion |
| Current Chroma ingestion embeds stock summaries | Approximate retrieval could be mistaken for exact price history | Reserve vector search for document chunks; use pandas structured queries for all market numbers |
| Financial documents are absent | Document RAG cannot provide useful company/report answers yet | Add synthetic test documents now; acquire/identify a real licensed corpus before evaluating usefulness |
| External provider is not selected | Live/current data is unavailable in deployed use | Keep integration optional; select a provider and validate access, licensing, coverage, rate limits, and timestamps before enabling |
| No dependency manifest and Python 3.14 environment | Reproducibility or provider/library compatibility failures | Add a lockable manifest and run an install/compatibility check before implementation; pin tested versions |
| LLM output can invent numbers or citations | Misleading financial answer | Compose from validated finding IDs; reject citations not present in retrieved evidence; keep calculations outside the model |
| Streamlit reruns and shared resources | Duplicate costly work or cross-session state leakage | Use narrow caching for immutable data/models and per-session request state; no mutable module-global conversational state |
| Numeric precision and split/dividend adjustments are unspecified | Comparison may not match adjusted-price conventions | Label raw fields and metric definitions; do not claim adjusted return until adjustment data/source is selected |
| Source timestamps/timezones vary | Ambiguous freshness labels | Store timestamps as timezone-aware UTC internally; display local/market context and original source time when available |
