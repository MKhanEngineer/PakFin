# Tasks: PakFin Financial Research Assistant

**Input**: Design documents from `/specs/001-financial-research/`

**Prerequisites**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `.specify/memory/constitution.md`

**Tests**: Included because the specification, constitution, and user explicitly require unit, integration, and end-to-end tests. Write tests before implementation tasks and use synthetic/temp fixtures; never mutate the protected datasets.

**Organization**: Setup and shared foundation first, followed by user-story phases in priority order. Future enhancements are clearly separated from MVP tasks.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Independent task that can proceed in parallel without editing the same files or depending on unfinished work.
- **[US]**: User story from `spec.md`; setup, foundation, and cross-cutting tasks have no story label.
- Every task names its target file path(s). Constrained entity fields cite the canonical entity and exact field in `data-model.md`.

## Path Conventions

Use the single Python project layout defined in `plan.md`: `src/pakfin/`, `streamlit_app.py`, `tests/`, and `specs/001-financial-research/`. Keep the existing `data/psx_5year_data.csv` and `data/psx_5year_data_original_backup.csv` as read-only inputs.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish the Python package, dependency configuration, and safe repository defaults.

- [X] T001 [P] Create the `src/pakfin/` package and `tests/unit/`, `tests/integration/`, `tests/e2e/`, and `tests/fixtures/` directories; add `src/pakfin/__init__.py` and `tests/conftest.py`.
- [X] T002 [P] Create `pyproject.toml` with project metadata, a Python range supported by the resolved MVP dependencies, runtime dependencies required by the MVP plan, pytest discovery configuration, and a minimal `dev` dependency group containing pytest; exclude FastAPI from MVP dependencies.
- [X] T003 [P] Update `.gitignore` to retain its existing `.env` and `data/` protections and ignore Python build/test artifacts plus generated `chroma_documents/` and supplied local `financial_documents/`; do not remove or narrow the existing `data/` rule.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Add validated environment configuration, safe logging, and a working test harness before feature work.

**⚠️ CRITICAL**: Complete this phase before any user-story phase.

- [X] T004 [P] Add `tests/unit/test_config.py` for default settings, environment-variable overrides, invalid values, optional provider configuration, and safe secret representation.
- [X] T005 Implement validated settings in `src/pakfin/config.py` using environment variables and an ignored local `.env`; define data/document/index paths plus `PAKFIN_CHAT_MODEL`, `PAKFIN_CHAT_MODEL_PROVIDER`, `PAKFIN_EMBEDDING_MODEL`, and optional external-provider settings; no committed credentials or active provider by default.
- [X] T006 [P] Add `tests/unit/test_logging_config.py` asserting configured level/format and that sentinel credential values do not appear in captured log output.
- [X] T007 Implement standard-library logging configuration and secret redaction in `src/pakfin/logging_config.py`; do not log settings objects, request credentials, or raw provider secrets.
- [X] T008 Add `.env.example` containing safe names/defaults for `PAKFIN_CHAT_MODEL`, `PAKFIN_CHAT_MODEL_PROVIDER`, `PAKFIN_EMBEDDING_MODEL`, data/document/index paths, and blank secret values; verify `.env.example` is not excluded by `.gitignore`.
- [X] T009 Provide shared temporary-path/test helpers in `tests/conftest.py` without opening the protected CSVs for writing; pytest discovery and test paths are configured in `pyproject.toml` during setup.
- [X] T010 Add and run `tests/unit/test_project_setup.py` to verify package import, settings initialization, and `pytest` discovery in a clean supported environment; document the foundation run command in `specs/001-financial-research/quickstart.md`.

**Checkpoint**: The package installs, configuration loads from environment, logs are safe, and the unit-test harness runs.

---

## Phase 3: User Story 1 - Research Historical PSX Prices (Priority: P1) 🎯 MVP

**Goal**: Search the existing local OHLCV dataset first, report coverage and missing observations, and preserve both downloaded source files.

**Independent Test**: Use synthetic CSV fixtures for known and missing symbol/date records; verify exact returned values, coverage/gaps, validation errors, and unchanged source hashes. Then run a read-only smoke query against the supplied dataset.

### Tests for User Story 1

- [X] T011 [P] [US1] Add `tests/unit/test_market_schema.py` for required types and validation of `Company.symbol`, `Company.name`, `Company.exchange`, `Historical Market Observation.symbol`, `Historical Market Observation.observation_date`, `Historical Market Observation.open`, `Historical Market Observation.high`, `Historical Market Observation.low`, `Historical Market Observation.close`, `Historical Market Observation.volume`, `Historical Market Observation.source_id`, `Historical Market Observation.retrieved_at`, and `Historical Market Observation.source_period` as defined in `data-model.md`.
- [X] T012 [P] [US1] Add `tests/unit/test_market_queries.py` for symbol/date filtering, inclusive ranges, absent records, reversed ranges, overlapping coverage, and no inference that weekends/holidays are missing sessions.
- [X] T013 [P] [US1] Add `tests/integration/test_download_psx_preservation.py` using mocked downloads and a temporary output directory; prove refresh writes outside both protected paths and leaves their SHA-256 hashes unchanged.
- [X] T014 [P] [US1] Add `tests/unit/test_external_data.py` for validated/stale/invalid/unavailable provider results, source identity, observation/retrieval timestamps, bounded retry outcomes, and no-provider behavior.
- [X] T015 [P] [US1] Add `tests/e2e/test_historical_lookup.py` using a temporary CSV and fake external provider to verify local-first lookup, historical labels, gaps, and graceful unavailable output.
- [X] T016 [P] [US1] Add `tests/integration/test_historical_search_ui.py` for symbol/date input and rendering of source, data period, table, and missing-coverage message.

### Implementation for User Story 1

- [X] T017 [US1] Implement `Company` and `Historical Market Observation` validation models in `src/pakfin/schemas.py`, applying the exact field types and constraints for `Company.symbol`, `Company.name`, `Company.exchange`, `Historical Market Observation.symbol`, `Historical Market Observation.observation_date`, `Historical Market Observation.open`, `Historical Market Observation.high`, `Historical Market Observation.low`, `Historical Market Observation.close`, `Historical Market Observation.volume`, `Historical Market Observation.source_id`, `Historical Market Observation.retrieved_at`, and `Historical Market Observation.source_period` from `data-model.md`.
- [X] T018 [US1] Implement read-only CSV loading, required-column checks, date/numeric normalization, row-quality checks, duplicate/conflict reporting, and source-period/provenance assignment in `src/pakfin/data/csv_loader.py` and `src/pakfin/data/validation.py`; never write to an input path.
- [X] T019 [US1] Implement structured symbol/date queries and explicit absent-observation/coverage reporting in `src/pakfin/data/market_queries.py`; use the CSV-backed dataframe and do not use vector retrieval or fill missing values.
- [X] T020 [US1] Change `download_psx.py` to write refreshed downloads only to a timestamped/versioned path under `data/refresh/`, validate the staged output, and refuse targets matching either protected CSV; do not promote a refresh over the canonical source automatically.
- [X] T021 [US1] Define the provider-independent external result/adapter boundary in `src/pakfin/providers/financial_data.py` and `src/pakfin/tools/external_data.py`; associate every `External Market Result.provider_id`, `External Market Result.symbol`, `External Market Result.metric`, `External Market Result.value`, `External Market Result.currency_or_unit`, `External Market Result.observation_time`, `External Market Result.retrieved_at`, `External Market Result.source_uri_or_reference`, and `External Market Result.status` with its canonical definition in `data-model.md`.
- [X] T022 [US1] Implement the first Streamlit historical-search view in `streamlit_app.py` and `src/pakfin/ui/views.py`; show local history as primary, distinguish historical from provider-supplied live values, and show coverage, source dates, tables, and unavailable states.

**Checkpoint**: Historical lookup and its UI work independently on fixtures; no query or staged refresh alters either protected CSV.

---

## Phase 4: User Story 2 - Ask a Financial Research Question (Priority: P1)

**Goal**: Route natural-language research questions to the necessary structured tools, document retrieval, or configured provider, then produce evidence-grounded answers.

**Independent Test**: Run an end-to-end question against fixture market data, a fixture report, and fake model/provider boundaries; verify each fact resolves to a source ID, calculations are deterministic, unsupported claims are withheld, and missing services produce clear status.

### Tests for User Story 2

- [X] T023 [P] [US2] Add `tests/unit/test_research_schemas.py` for the canonical fields and constraints of `Research Request`, `Research Finding`, and `Research Report / Answer` in `data-model.md`, including intent/status/evidence/data-classification enums, date ordering, source references, and timestamps.
- [X] T024 [P] [US2] Add `tests/unit/test_evidence.py` for source-ID resolution, conflicting/incomplete evidence, fact/calculation/analysis/assumption labels, and rejection of unsupported or invented citation IDs.
- [X] T025 [P] [US2] Add `tests/unit/test_research_tools.py` for LangChain tool input validation and deterministic invocation of structured price/document/provider boundaries using fakes, plus `tests/unit/test_model_factory.py` for configured, missing, and invalid LangChain model settings.
- [X] T026 [P] [US2] Add `tests/integration/test_research_graph.py` for LangGraph routing of historical, document, mixed-source, ambiguous, and unavailable requests with fake dependencies.
- [X] T027 [P] [US2] Add `tests/unit/test_answer.py` proving answer generation can cite only validated findings and visibly separates facts, analysis, assumptions, historical/live data, and limitations.
- [X] T028 [P] [US2] Add `tests/integration/test_research_ui.py` for natural-language submission and display of answer status, source references, relevant dates, and unavailable-information messages.
- [X] T029 [P] [US2] Add `tests/e2e/test_research_question.py` for a natural-language market question using fixture CSV data and fake model/provider dependencies; assert source provenance and no unsupported numeric claim.

### Implementation for User Story 2

- [X] T030 [US2] Implement `Research Request`, `Research Finding`, and `Research Report / Answer` models in `src/pakfin/schemas.py`; explicitly implement every field and constraint for `Research Request.request_id`, `Research Request.question`, `Research Request.intent`, `Research Request.symbols`, `Research Request.date_range`, `Research Request.metrics`, `Research Request.requested_at`, `Research Finding.finding_id`, `Research Finding.kind`, `Research Finding.claim`, `Research Finding.value`, `Research Finding.unit`, `Research Finding.period`, `Research Finding.source_ids`, `Research Finding.calculation_definition`, `Research Finding.evidence_status`, `Research Report / Answer.request_id`, `Research Report / Answer.summary`, `Research Report / Answer.findings`, `Research Report / Answer.source_references`, `Research Report / Answer.unavailable_items`, `Research Report / Answer.generated_at`, and `Research Report / Answer.data_classification` from `data-model.md`.
- [X] T031 [US2] Implement finding/source validation and citation-ID resolution in `src/pakfin/research/evidence.py`; block factual answer composition when a finding has no valid source or is invalid/conflicting without a disclosure.
- [X] T032 [US2] Implement LangChain-compatible tools in `src/pakfin/tools/research_tools.py` and a provider-neutral `init_chat_model` factory in `src/pakfin/research/model_factory.py`; use configured model settings, fail safely when no model is configured, and keep numerical calculations outside the language model.
- [X] T033 [US2] Implement one explicit LangGraph workflow in `src/pakfin/research/graph.py` with request interpretation, conditional source routing, tool/retriever execution, evidence validation, and answer handoff; do not create multiple autonomous agents.
- [X] T034 [US2] Implement evidence-grounded answer formatting in `src/pakfin/research/answer.py`; reject citations absent from validated findings and label facts, analysis, assumptions, data periods, and limitations.
- [X] T035 [US2] Add the natural-language research interaction to `streamlit_app.py` and `src/pakfin/ui/views.py`, calling the transport-independent graph/service and rendering its structured answer contract.

**Checkpoint**: A user can ask a question and receive a sourced or explicitly partial/unavailable answer without the model inventing citations or calculations.

---

## Phase 5: User Story 3 - Compare Companies (Priority: P2)

**Goal**: Compare at least two companies over a common period with deterministic, consistently defined metrics and visible coverage differences.

**Independent Test**: Compare fixture symbols with full, partial, and non-overlapping records; verify the calculation basis, period alignment, result table/chart, and unavailable metric handling.

### Tests for User Story 3

- [ ] T036 [P] [US3] Add `tests/unit/test_metrics.py` for unadjusted close-price absolute/percentage change and average volume calculations, including empty inputs, zero starting close, missing rows, and rounding.
- [ ] T037 [P] [US3] Add `tests/integration/test_company_comparison.py` for symbol/date alignment, visible coverage gaps, missing-input explanations, and stable output units.
- [ ] T038 [P] [US3] Add `tests/integration/test_comparison_ui.py` for selecting two or more symbols/periods and rendering a labeled comparison table and chart.
- [ ] T039 [P] [US3] Add `tests/e2e/test_company_comparison.py` for a complete fixture-based comparison with supported and unavailable metrics.

### Implementation for User Story 3

- [ ] T040 [US3] Implement reusable deterministic comparison functions in `src/pakfin/tools/metrics.py`; define the supported unadjusted metrics and formula/rounding in the module and return inputs, dates, units, and missing coverage with each result.
- [ ] T041 [US3] Implement the comparison service in `src/pakfin/tools/comparison.py` using structured observations and `data-model.md` definitions for `Comparison` and `Historical Market Observation.symbol`, `Historical Market Observation.observation_date`, `Historical Market Observation.close`, and `Historical Market Observation.volume`; never treat missing values as zero.
- [ ] T042 [US3] Add the comparison table and chart to `src/pakfin/ui/views.py` and connect it from `streamlit_app.py` using native Streamlit display/chart capabilities unless evaluation shows a required gap.

**Checkpoint**: Comparison results use identical metric definitions and explicit shared periods, and unavailable values remain visibly unavailable.

---

## Phase 6: User Story 4 - Research Financial Documents and Create a Report (Priority: P2)

**Goal**: Answer document questions and generate readable reports with document locations, dates, source identities, and separated facts/analysis/assumptions.

**Independent Test**: Index synthetic text/PDF documents in a temporary Chroma directory, ask a factual question and request a company report, then verify citations, dates, empty-corpus behavior, and no fabricated document references.

### Tests for User Story 4

- [ ] T043 [P] [US4] Add `tests/unit/test_document_schemas.py` for all required/optional fields, types, and constraints of `Financial Document` and `Document Chunk` in `data-model.md`, including stable IDs, content hash, source path, publication date, page/section, and chunk order.
- [ ] T044 [P] [US4] Add `tests/unit/test_document_ingest.py` for supported text/HTML/PDF fixtures, empty or unreadable files, metadata extraction, page/section preservation, and deterministic chunk identities.
- [ ] T045 [P] [US4] Add `tests/integration/test_document_search.py` using a temporary Chroma directory and fake embeddings; verify document/issuer/period metadata filters and returned citation locations.
- [ ] T046 [P] [US4] Add `tests/integration/test_report_generation.py` for source-backed report sections, missing evidence, conflicting document statements, and facts/analysis/assumption labels.
- [ ] T047 [P] [US4] Add `tests/integration/test_document_research_ui.py` for document question/report requests, source expansion, page/section references, publication dates, and empty-corpus messages.
- [ ] T048 [P] [US4] Add `tests/e2e/test_document_research_report.py` using a synthetic financial report; assert citations resolve to exact source chunks and no unsupported figure is introduced.

### Implementation for User Story 4

- [ ] T049 [US4] Implement `Financial Document` and `Document Chunk` models in `src/pakfin/schemas.py`, explicitly mapping `Financial Document.document_id`, `Financial Document.title`, `Financial Document.issuer_or_subject`, `Financial Document.document_type`, `Financial Document.publication_date`, `Financial Document.source_uri`, `Financial Document.content_hash`, `Financial Document.language`, `Document Chunk.chunk_id`, `Document Chunk.document_id`, `Document Chunk.text`, `Document Chunk.page_number`, `Document Chunk.section_path`, `Document Chunk.chunk_index`, `Document Chunk.issuer_or_subject`, and `Document Chunk.publication_date` to their canonical definitions in `data-model.md`.
- [ ] T050 [US4] Implement local text/HTML/PDF parsing, structural chunking, content hashing, and citation metadata preservation in `src/pakfin/retrieval/document_ingest.py`; never write extracted output over original financial documents.
- [ ] T051 [US4] Implement document-only local Chroma indexing and metadata-filtered section retrieval in `src/pakfin/retrieval/document_search.py`; persist under `chroma_documents/`, keep a separate collection from legacy `chroma_db/`, and never use this retrieval path for numerical market queries.
- [ ] T052 [US4] Implement evidence-backed report assembly in `src/pakfin/research/report.py` using validated findings and the `Research Report / Answer` contract; include sources/dates and separate facts, analysis, assumptions, and unavailable items.
- [ ] T053 [US4] Connect actual document retrieval to the LangGraph workflow in `src/pakfin/research/graph.py` while preserving fakeable retriever boundaries and citation validation.
- [ ] T054 [US4] Add report composition and source-location display to `src/pakfin/ui/views.py` and `streamlit_app.py`, including a clear response when no source document is available.

**Checkpoint**: Document answers cite retrieved passages and reports retain evidence provenance; market calculations still use structured data tools.

---

## Phase 7: Polish & Cross-Cutting Concerns (MVP)

**Purpose**: Validate security, performance, source integrity, integration behavior, and the full quickstart path.

- [ ] T055 [P] Add `tests/integration/test_secret_safety.py` to verify model/provider credentials are absent from UI responses and captured logs, and verify `.env` remains ignored while `.env.example` is safe to share.
- [ ] T056 [P] Add performance acceptance checks in `tests/e2e/test_performance_targets.py` for local-query and document/external-source completion targets in `spec.md` under the agreed evaluation environment; report timings without relaxing the specification thresholds.
- [ ] T057 Run a first-use usability evaluation and record whether users complete a historical search and distinguish historical from live results in `specs/001-financial-research/quickstart.md` (SC-005).
- [ ] T058 Add a read-only dataset immutability check in `tests/integration/test_protected_datasets.py` that hashes both actual protected CSV files around supported load/query/ingestion workflows; all mutation tests must use temporary copies.
- [ ] T059 Run every command and scenario in `specs/001-financial-research/quickstart.md`, fix failures, and update that guide to match the implemented package and environment configuration.
- [ ] T060 Run the full unit, integration, and end-to-end test suite and record the result in `specs/001-financial-research/quickstart.md`; confirm the user stories' independent tests and success criteria are covered.

---

## Deferred Future Enhancements (Not MVP)

These tasks are intentionally not part of the MVP implementation sequence. Start them only after the relevant provider, deployment, or language scope has been selected and separately approved/spec'ed.

- [ ] T061 FUTURE: Select and document an approved LangChain chat-model provider/model and its credential process; add its optional integration dependency to `pyproject.toml` and provider-backed validation to `tests/integration/test_model_provider.py` before enabling model-driven deployment.
- [ ] T062 FUTURE: Select and document an approved live financial-data provider, then implement its concrete adapter and contract tests in `src/pakfin/providers/`, `tests/integration/test_financial_provider.py`, `pyproject.toml`, and `specs/001-financial-research/contracts/financial-data-provider.md`; assess PSX coverage, timestamps, terms, limits, and credentials before enabling it.
- [ ] T063 FUTURE: Add a separate FastAPI transport only after an independent API consumer is approved; reuse domain services and contracts in `src/pakfin/api/`, add API contract tests in `tests/contract/`, and add FastAPI dependencies to `pyproject.toml` as an optional extra.
- [ ] T064 FUTURE: Add Urdu/multilingual retrieval, OCR, or additional document formats only after a representative licensed corpus is supplied; document model/quality decisions in `specs/001-financial-research/research.md` and add fixtures/tests under `tests/fixtures/` and `tests/integration/`.

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; T001–T003 can proceed in parallel.
- **Foundational (Phase 2)**: Depends on Setup; blocks all user stories. Configuration and logging tests precede their implementations.
- **US1 (Phase 3, P1)**: Depends on Foundation; delivers the MVP historical-price lookup.
- **US2 (Phase 4, P1)**: Depends on US1's structured market query/provider boundaries and Foundation; its fake-backed independent test does not require a selected production provider.
- **US3 (Phase 5, P2)**: Depends on US1's observation schema/query service; can use fixture data and is independent of model generation.
- **US4 (Phase 6, P2)**: Depends on US2's request/finding and citation contracts; indexed documents are kept separate from market data.
- **Polish (Phase 7)**: Depends on all MVP user stories selected for release.
- **Deferred future tasks (T061–T064)**: Excluded from MVP and require the decisions/approval stated above.

### User Story Dependencies

- **US1 (P1)**: Starts after Foundation; no other story dependency.
- **US2 (P1)**: Starts after US1 for structured data tools; document retrieval is initially fakeable and integrated through the US4 retriever boundary.
- **US3 (P2)**: Starts after US1; does not require US2 or US4.
- **US4 (P2)**: Uses schemas/evidence interfaces from US2; it supplies real document ingestion/retrieval/report functions.

### Within Each User Story

- Test tasks precede their implementation tasks.
- Schemas and validated sources precede query/retrieval services; services precede graph/UI integration.
- Tasks that edit the same file are sequential, even when distinct test tasks are parallelizable.
- A story checkpoint is passed only when its independent test criteria succeed.

### Parallel Opportunities

- **Setup**: T001, T002, and T003 edit separate paths and can run in parallel.
- **Foundation**: T004 and T006 tests can be authored in parallel; configuration/logging implementation tasks remain sequential after their tests.
- **US1**: T011, T012, T013, T014, T015, and T016 use separate test files; execute only after test infrastructure is ready and respect dependencies on implemented services when running them.
- **US2**: Schema, evidence, tool, graph, answer, UI, and E2E test files can be authored in parallel; implementation order follows the task sequence.
- **US3**: Metric, comparison integration, UI, and E2E tests touch separate files and may be authored in parallel; service/UI code remains ordered.
- **US4**: Schema, parser, Chroma, report, UI, and E2E test files are independent; implementation tasks follow test-first order and graph wiring follows the retriever.
- **Polish**: T055–T058 can run independently where their environments do not contend; final quickstart/full-suite tasks wait for all required MVP work.

## Parallel Example: Project Foundation

```text
Task: T001 Create src/pakfin/ and tests/ structure
Task: T002 Create pyproject.toml
Task: T003 Update .gitignore and create .env.example
```

## Implementation Strategy

### MVP First

1. Complete Setup and Foundational phases.
2. Complete US1 and validate historical lookup, missing-record handling, and source immutability.
3. Complete US2 for sourced natural-language research; use fake model/provider boundaries until credentials/provider selection are available.
4. Complete US3 comparisons and US4 document research/reporting for the specified first release.
5. Complete cross-cutting tests and quickstart validation. Keep FastAPI and concrete provider selection outside the MVP until approved.

### Incremental Delivery

1. Foundation → installable package, environment settings, safe logging, and passing basic tests.
2. US1 → useful local historical-data MVP, independent of live APIs.
3. US2 → routed, evidence-grounded research answers.
4. US3 → supported company comparisons and charts.
5. US4 → document RAG and cited research reports.
6. Polish → performance, source immutability, credential safety, and full end-to-end validation.

## Requirement Traceability

| Specification items | Implementing tasks |
|---|---|
| FR-001, FR-018 (question/search UI) | T016–T022, T028–T035 |
| FR-002, FR-003, FR-004 (local history, queries, missing values) | T011–T019, T015 |
| FR-005, FR-006, FR-007, FR-017 (optional external data, failure, classification/timestamps) | T014, T021, T032–T033, T055, T062 (concrete provider deferred) |
| FR-008, FR-010, FR-011, FR-019, FR-020 (evidence, validation, trends, ambiguity, research boundary) | T023–T029, T046–T052 |
| FR-009 (document retrieval and references) | T043–T051, T053 |
| FR-012, FR-013 (company comparisons/calculations) | T036–T039 |
| FR-014, FR-015 (reports and graceful limitations) | T027–T035, T046–T054 |
| FR-016 (preserve downloaded PSX files) | T003, T018, T013–T020, T058 |
| NFR-001, NFR-002 and SC-006, SC-007 (response targets) | T056, T060 |
| NFR-003, NFR-004 and SC-001, SC-002, SC-003, SC-004 (evidence/calculation correctness) | T011–T015, T023–T034, T036–T039, T045–T048, T059 |
| NFR-005 and SC-005 (first-use task success) | T016–T022, T038–T042, T047, T057, T060 |
| NFR-006, NFR-007, NFR-008, NFR-009 (labels, graceful failure, secrets, immutability) | T006–T008, T014–T022, T027–T035, T045–T058 |

## Notes

- Every MVP task starts unchecked; mark it complete only after its described change and relevant validation actually pass.
- Existing CSVs are read-only. The refresh test must use temporary outputs, and the downloader change must be reviewed before any real refresh is run.
- No real financial documents or production provider credentials were found. Fixture-backed tests are required; live provider enablement is a gated future decision.
- FastAPI is explicitly deferred, while Streamlit is the MVP user interface.
