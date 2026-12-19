# PakFin Project History and Handover

Updated: 2026-12-17

## Project

- **Name:** PakFin
- **Purpose:** A Pakistan-focused financial research assistant.
- **Development approach:** Spec-Driven Development using Spec-Kit.
- **Task breakdown:** `specs/001-financial-research/tasks.md` contains 64 tasks.
- **Historical data:** `data/psx_5year_data.csv` and `data/psx_5year_data_original_backup.csv` are present.

## Current verified status

- Project specifications and task breakdown are present under `specs/001-financial-research/`.
- Task list has 64 tasks. T010, T014–T016, T021–T023, and T030–T035 are checked after implementation/test verification. T024–T029 are checked as test-authoring tasks.
- The specification requirements checklist has 16/16 items checked. The user reports that US2 underwent inspection/testing; the repository has no separate US2-specific checklist, so that reported US2 checklist result cannot be independently confirmed here. A completed specification checklist is not evidence of implementation or passing tests.
- US2 implementation currently includes research schemas, evidence validation/citation resolution, research tools, a model factory, a single LangGraph workflow, answer formatting, and a Streamlit research interface. T030–T035 implementation tasks are checked. The final acceptance review found open runtime and requirement-level gaps; do not treat US2 as accepted based only on task checkboxes or passing tests.
- The final repository suite passed 164 tests. Detailed acceptance findings and the preceding defect-fix run are recorded below.
- An earlier session's test attempts failed because pytest was not installed; that environment issue was resolved during the 2026-12-13 T010 session below. The current verified results are recorded there.
- `git status --short` showed the project files as untracked at the start of the session; this appears to be the repository's current baseline. The working tree also contained generated caches. No baseline files were altered.
- The reported US3 and US4 state is “not started.” Repository task statuses support this: T036–T042 (US3) and T043–T054 (US4) are unchecked.
- **Resume review (2026-12-13, before T010 completion):** T010's test file and quickstart command existed, but its required run was unverified because pytest was absent. The project virtual environment was Python 3.14.4, within `pyproject.toml`'s supported range. `pyproject.toml` declared pytest in the `dev` extra. `langchain` and `langgraph` were present in the environment but not declared direct dependencies; `langchain-openai` and `streamlit` were absent. The full dependency/test follow-up is recorded below.
- Repository task counts before T010 completion were 16 checked and 48 unchecked. T014–T016 test paths are not uniformly absent: `tests/e2e/test_historical_lookup.py` exists for T015, but it covers only local fixture lookup and no fake provider; the full T015 acceptance scope remains unverified.
- Existing root-level `ingest.py` builds monthly summaries from the protected PSX CSV and writes vector records to `./chroma_db`. This legacy behavior is not represented as a task in the current 64-task breakdown and differs from the plan's rule that vector retrieval is for financial documents, not numerical market queries. Do not assume it is part of the planned implementation.

## Session history

### 2026-12-13 — Project tracking setup and status review

- **Completed:** Added this handover document and reviewed the task list, US2 data model/contract, current schemas, existing relevant tests, and repository state.
- **Files created:** `history.md`.
- **Files modified/deleted:** None.
- **Tests actually executed:** `.venv/bin/python -m pytest -q`; `python -m pytest -q`. Both stopped because pytest is unavailable; zero tests ran.
- **Remaining problems:** US2 completion is reported externally but not evidenced by repository artifacts. US2 tasks are unchecked and implementation is absent from the inspected source tree. The environment needs pytest installed before test status can be established.
- **Next task:** T010 is the first incomplete task in `tasks.md`. Before progressing to later stories, complete T010's setup verification and document its run command when a supported environment with pytest is available. US2's first task is T023; resolve the discrepancy between the reported US2 inspection and the unchecked task list/absent implementation before marking any US2 task complete. US3 should not start automatically because US2 completion is unverified.

### 2026-12-13 — Resume position reconstructed

- **Completed:** Re-read this handover, the full task breakdown and relevant plan/spec/quickstart; enumerated task checkboxes; checked the T010/T015 artifacts, source inventory, current Python environment, and declared/installed test and feature dependencies.
- **Files created/modified/deleted:** Updated `history.md` only with the verified T010 status, environment/dependency state, task counts, and legacy ingest observation. No feature code or task checkboxes changed.
- **Tests executed:** None. The previous pytest failure is documented above; this review avoided repeating that unsuccessful command.
- **Remaining problems:** T010's setup test has not been executed. Existing feature tests generally have no verified passing result in this environment. US1 tasks T014–T016 and T021–T022 are incomplete; US2 tasks T023–T035 are incomplete and have unmet prerequisites.
- **Next task:** T010. Run the foundation verification after installing the declared dev extra in the project virtual environment.

### 2026-12-13 — T010 completed and verified

- **Completed:** Installed the declared development extra into the existing `.venv`, verified the T010 setup checks, and marked T010 complete. The existing `quickstart.md` already documented the foundation run command, so it did not need modification.
- **Files modified:** `specs/001-financial-research/tasks.md` (T010 checkbox); `history.md` (current status and this session record). No feature code or dependency declarations changed.
- **Dependencies installed:** `python -m pip install -e '.[dev]'` succeeded. It installed pytest 9.2.0, iniconfig, pluggy, and PakFin in editable mode; declared runtime dependencies were already installed. The first sandboxed attempt failed on DNS resolution for `pypi.org`; the requested install succeeded on retry with network access.
- **Tests executed and results:** `python -m pytest -q tests/unit/test_project_setup.py` — 2 passed in 0.05s. `python -m pytest -q tests/unit` — 33 passed in 1.39s. Both ran with Python 3.14.4 in `.venv`.
- **Remaining problems:** No T010 issues remain. The remaining user-story work is unchanged; US1 tasks T014–T016 and T021–T022 remain unchecked, and US2 T023–T035 has not started. The absent optional Streamlit and `langchain-openai` packages do not block T010.
- **Next task:** T014, the next unchecked task in task order. It is an US1 provider-boundary test task; do not skip ahead to US2.

### 2026-12-13 — T021 external provider boundary implemented

- **Completed:** Added typed provider requests and results with canonical external market fields/statuses, timezone-aware observation/retrieval provenance, a provider protocol, bounded transient retries, safe failure handling, and an explicit no-provider unavailable outcome. Marked T021 complete after focused and unit-suite verification.
- **Files created:** `src/pakfin/providers/__init__.py`, `src/pakfin/providers/financial_data.py`, `src/pakfin/tools/__init__.py`, `src/pakfin/tools/external_data.py`, and `tests/unit/test_external_data_boundary.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T021 checkbox) and `history.md`. No dependencies were installed or project dependency declarations changed.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_external_data_boundary.py` — 17 passed. `.venv/bin/python -m pytest -q tests/unit` — 50 passed. An initial focused run found a test/message wording mismatch; the no-provider message was clarified and both final runs passed.
- **Remaining problems:** T014 remains unchecked. Its dedicated `tests/unit/test_external_data.py` has not yet been authored; T021's boundary tests are in a separate file. No production provider is selected/configured, as intended. Other US1 tasks remain as previously recorded.
- **Next task:** T014, to add the specified provider-result, status, provenance, retry, and no-provider test coverage against the now-implemented T021 boundary.

### 2026-12-13 — T014 provider-boundary tests completed

- **Completed:** Added and verified the dedicated provider behavior test module against the implemented T021 API, covering result value/source validation, all statuses, source identity, observation/retrieval timestamps, bounded transient retries and retry delays, no-provider output, and safe failure handling. Marked T014 complete.
- **Files created/renamed:** `tests/unit/test_external_data.py` now contains the provider boundary tests previously in `tests/unit/test_external_data_boundary.py`; the old filename was removed to avoid duplicate coverage. Added an assertion that a validated provider result preserves its source and timestamps through the boundary call.
- **Files modified:** `specs/001-financial-research/tasks.md` (T014 checkbox) and `history.md`. No production code or dependencies changed.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_external_data.py` — 18 passed in 0.08s. `.venv/bin/python -m pytest -q tests/unit` — 51 passed in 1.17s.
- **Remaining problems:** No T014 issues remain. T015 is the next unchecked task; no work on it was started.
- **Next task:** T015, the fixture-based end-to-end historical lookup test with a fake external provider.

### 2026-12-13 — T022 historical search integration implemented

- **Completed:** Added a local-first search flow and Streamlit view. Existing local observations, source IDs, coverage, and calendar gaps are displayed as historical data. External requests occur for current-data requests, no local observations, or requests extending beyond local source coverage. Provider values render in a separate section with provider/source identity and observation/retrieval timestamps; nonvalidated values are withheld. Unavailable responses preserve local results and identify the latest local data date.
- **Files created:** `src/pakfin/ui/__init__.py`, `src/pakfin/ui/views.py`, `streamlit_app.py`, and `tests/unit/test_historical_search_flow.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T022 checkbox) and `history.md`. No packages were installed and no dependency declarations changed.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_historical_search_flow.py` — 9 passed in 0.79s. `.venv/bin/python -m pytest -q tests/unit` — 60 passed in 0.86s. The Streamlit view was exercised with a Streamlit-compatible test double; the actual Streamlit runtime was not launched in this environment.
- **Remaining problems:** T015's dedicated end-to-end test and T016's UI integration test remain unchecked and unchanged. No provider is selected in the default app configuration, so it uses the explicit unavailable path when provider data is needed. No concrete production provider is part of this task.
- **Next task:** T015, to verify the integrated historical lookup and fake-provider fallback end to end. T016 remains separate and was not started.

### 2026-12-13 — T015 end-to-end historical lookup verified

- **Completed:** Expanded the T015 E2E test to drive the integrated historical search view using temporary PSX CSV data and a fake provider. Coverage includes local-first behavior, exact historical rows/source IDs, calendar gaps, out-of-coverage provider fallback, distinct historical and current/live labels, provider/source/timestamp preservation, missing local data, and provider unavailable/failure handling. Marked T015 complete after focused and unit verification.
- **Files modified:** `tests/e2e/test_historical_lookup.py` (replaced the local-query-only check with end-to-end flow cases), `specs/001-financial-research/tasks.md` (T015 checkbox), and `history.md`. No production code or dependencies changed.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/e2e/test_historical_lookup.py` — 5 passed in 0.64s. `.venv/bin/python -m pytest -q tests/unit` — 60 passed in 0.89s.
- **Remaining problems:** T016 UI integration tests remain unchecked and were not started.
- **Next task:** T016, the symbol/date UI input and rendering integration test.

### 2026-12-13 — T016 historical-search UI integration verified

- **Completed:** Added integration tests for the existing historical-search view. Tests drive the actual symbol/date input interface and verify selected-symbol results, source row references, local coverage, unobserved calendar gaps, separate current-provider rendering with source and timestamps, and missing-symbol/provider-unavailable messaging. Marked T016 complete after focused and full-suite verification.
- **Files created:** `tests/integration/test_historical_search_ui.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T016 checkbox) and `history.md`. No production code or dependencies changed.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/integration/test_historical_search_ui.py` — 3 passed in 0.67s. `.venv/bin/python -m pytest -q` — 70 passed in 1.23s.
- **Remaining problems:** No T016 issues remain. No packages were installed. US2 tasks remain unchecked and have not been started.
- **Next task:** T023, the first unchecked task after completion of the US1 phase: add research request/finding/answer schema tests. Follow the task dependencies and review US2 specifications before beginning.

### 2026-12-13 — README and Git checkpoint preparation

- **Completed:** Inspected Git state before editing: branch `main`, base commit `741392b` (`first commit`), configured remote `origin` at `https://github.com/MKhanEngineer/PakFin.git`, and a working tree containing the project as untracked files. Replaced the one-line README with a source-verified project guide. The current task list already marks T016 complete, despite the checkpoint request describing development as paused before T016; T023 is the next incomplete task.
- **README scope:** Documents implemented historical search/provider boundary, actual declared dependencies and environment names, commands, project layout, development status, and limitations. It explicitly notes that Streamlit is used by the UI code but is not declared as a dependency, and that the real Streamlit runtime has not been launched.
- **Checkpoint scope reviewed/staged:** README, project source and scripts, tests, `pyproject.toml`, `.env.example`, `.gitignore`, `.agents/skills/`, `.specify/`, `specs/001-financial-research/`, and this history. Excluded protected `data/` CSVs (both 3 MB files), `.venv/`, `.env`, caches, nested `PakFin/.git`, and the unused empty `luck.csv`. The staged change review found no ignored data, secrets, or nested repository content.
- **Files modified:** `README.md`, `history.md`, and trailing whitespace only in `src/pakfin/providers/financial_data.py` to clear `git diff --check`. Other application and specification files are included as the current untracked project baseline.
- **Tests executed:** None for this documentation/checkpoint task. The latest recorded full suite remains 70 passed in the T016 session; no feature behavior changed.
- **Remaining issues:** The configured GitHub remote is HTTPS. Commit and push outcomes are reported in the final checkpoint report. Streamlit's missing dependency declaration and the task-status mismatch are documented above and were not changed as part of this checkpoint.
- **Next task:** T023 after the checkpoint, subject to the user's development direction.

### 2026-12-15 — US1 final review

- **Review outcome:** The local historical-search core is implemented and its fixture-driven flow is verified. T011–T022 are checked in `tasks.md`; this review did not change task checkboxes. The implementation reads and validates the CSV, reports row issues and duplicate conflicts, queries symbol/date ranges inclusively, preserves missing observations as gaps, and invokes the optional provider for current or out-of-source-coverage requests. The UI keeps historical and provider values in separate labeled tables and shows source/provenance timestamps and local coverage.
- **Test results:** Focused US1 source, query, provider, flow, E2E, UI integration, and protected-download tests: 60 passed in 1.02s. Full suite: 70 passed in 0.98s.
- **Actual-data smoke check:** Read the primary `data/psx_5year_data.csv` without writing it. The loader accepted 37,168 observations across 29 symbols, reported 13 invalid/duplicate row issues, and found source coverage 2021-12-09 through 2026-12-07. A one-day BAFL query returned the sourced 2021-12-09 row; a request after source coverage returned no local rows and `ExternalDataUnavailable` with no provider configured. This is a smoke check, not the specification's 20-query SC-001 validation.
- **Remaining acceptance caveats:** The actual Streamlit runtime/browser was not launched; UI integration tests use a compatible test double. The screen offers symbol/date controls rather than a natural-language question input, so US1 acceptance scenario 5 / FR-001 is not demonstrated by the implemented search screen (the broader research-question interface is intended for US2). No production external provider is configured; fallback behavior is verified with a fake provider and the no-provider path. User usability, latency targets, and the 20-query success criterion have not been measured.
- **Files changed in this review:** `history.md` only. No feature code, tests, or task status was changed. No packages were installed.
- **Next task:** US1's structured historical-search flow has evidence to proceed to US2. Preserve the listed interface/runtime/validation caveats as open evidence gaps; do not treat them as newly implemented.

### 2026-12-15 — T023 research schema tests authored

- **Completed:** Added the T023 contract tests for the planned `ResearchRequest`, `ResearchFinding`, and `ResearchAnswer` schema types, including nested source references and coverage. Coverage includes required fields, supported/unknown enum values, ordered dates, UTC-normalized aware timestamps, source identity/type, optional source timestamps, and calculation definition constraints. Marked T023 complete as the test-authoring task; no schema implementation was added.
- **Files created:** `tests/unit/test_research_schemas.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T023 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_research_schemas.py` — 34 failed in 0.44s. Each failure is caused by the corresponding research schema class not yet existing in `src/pakfin/schemas.py`; this is expected until T030. No passing result is claimed.
- **Remaining problems:** T030 must implement the tested schemas before this focused test module can pass. No packages were installed and no feature implementation was changed.
- **Next task:** T024, the US2 evidence/source-validation test task, in the listed Spec-Kit order. Do not begin later tasks without direction.

### 2026-12-15 — T024 evidence validation tests authored

- **Completed:** Added focused evidence-contract tests for resolving finding source IDs, rejecting unknown/invented citations and conflicting source identities, preventing conflicting/incomplete/unavailable evidence from supporting factual claims, and allowing disclosed unavailable findings/assumptions. Also covered typed fact/calculation/analysis/assumption findings, calculation basis and source inputs, external-provider identity and observation/retrieval provenance, required source identity metadata, and document references whose publication date/page/section are genuinely unknown. Marked T024 complete as the test-authoring task; no production code was added.
- **Files created:** `tests/unit/test_evidence.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T024 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_evidence.py` — 16 failed in 0.25s because `pakfin.research.evidence` does not exist yet. The schema types used by these tests are also pending T030. This is an expected test-first red result; no passing result is claimed.
- **Remaining problems:** T030 must supply the schema types and T031 must implement the evidence validator before these tests can pass. No packages were installed; T023 tests were not modified or rerun.
- **Next task:** T025, the LangChain tool and model-factory test task, per `tasks.md`. Do not begin it automatically.

### 2026-12-15 — T025 research tool and model-factory tests authored

- **Completed:** Added tests for validated historical-price tool inputs/results using the existing fixture-backed query service; fake document-retriever invocation, filters, empty input, and safe retrieval failure; and fake provider invocation, request fields, provenance preservation, invalid periods, and explicit no-provider outcomes. Added model-factory tests for configured provider/model/key forwarding, missing settings, invalid model initialization, and credential non-disclosure. Marked T025 complete as the test-authoring task; no production code was changed.
- **Files created:** `tests/unit/test_research_tools.py` and `tests/unit/test_model_factory.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T025 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_research_tools.py tests/unit/test_model_factory.py` — 15 failed in 0.83s because `pakfin.tools.research_tools` and `pakfin.research.model_factory` are not implemented yet (T032). No passing result is claimed.
- **Remaining problems:** The T032 tool and model-factory implementation is required before these tests can pass. T023/T024 tests remain dependent on T030/T031. No packages were installed and no unrelated tests were changed.
- **Next task:** T026, the US2 research-graph integration tests, is next in the test-task listing. Do not start it automatically.

### 2026-12-15 — T026 research graph integration tests authored

- **Completed:** Added graph integration cases for historical-only, document-only, mixed-source, clarification-before-tools, provider failure with local evidence retained, unavailable required sources, evidence-validation rejection before answer handoff, and safe handling of raw tool failures. Fakes record routing, tool calls, evidence collection, and answer-generation order. Marked T026 complete as the test-authoring task; no production code was added.
- **Files created:** `tests/integration/test_research_graph.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T026 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/integration/test_research_graph.py` — 8 failed in 0.27s because `pakfin.research.graph` does not exist yet (T033). No passing result is claimed.
- **Remaining problems:** T033 must implement the graph before these cases can pass; graph integration also depends on the T030–T032 schemas, evidence validator, and tools. No packages were installed and T027 or later tasks were not started.
- **Next task:** T027, the evidence-grounded answer-formatting tests, per the US2 test-task order. Do not start it automatically.

### 2026-12-15 — T027 answer-formatting tests authored

- **Completed:** Added answer-format contract tests for facts with source IDs, source names/references and dates; calculations with values, units, periods, definitions and rounding; distinct fact/analysis/assumption labels; separate historical/live labeling with provider provenance; unavailable information and limitations; withholding conflicting factual claims; and rejection of citations absent from the source references. Marked T027 complete as a test-authoring task; no production code was changed.
- **Files created:** `tests/unit/test_answer.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T027 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_answer.py` — 7 failed in 0.13s because `ResearchAnswer` is not yet implemented in `src/pakfin/schemas.py` (T030). The formatter in `src/pakfin/research/answer.py` (T034) is also absent, so tests did not reach formatter behavior. No passing result is claimed.
- **Remaining problems:** T030 and T034 implementations are required before these tests can pass. No packages were installed and no unrelated tests were changed.
- **Next task:** T028, the natural-language research UI integration tests, per the US2 test-task order. Do not start it automatically.

### 2026-12-15 — T028 research UI integration tests authored

- **Completed:** Added fake-Streamlit integration tests for unchanged natural-language question submission, structured answer/status rendering, distinct fact/analysis/assumption labels, citation/source/date display, unavailable information and limitations, clarification without unsupported claims, research errors, empty input, and withholding an unverified numeric claim. Marked T028 complete as a test-authoring task; production UI code was not changed.
- **Files created:** `tests/integration/test_research_ui.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T028 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/integration/test_research_ui.py` — 7 failed in 0.66s because `render_research_ui` is not implemented in `src/pakfin/ui/views.py` (T035). No passing result is claimed.
- **Remaining problems:** T035 must add the US2 view before these UI checks can pass; the answer/schema/graph implementations are also still pending. No packages were installed and US1 UI code was not changed.
- **Next task:** T029, the fixture-based end-to-end research-question tests, per the US2 test-task order. Do not start it automatically.

### 2026-12-15 — T029 end-to-end research tests authored

- **Completed:** Added fixture-backed E2E cases composing the local CSV loader, planned LangChain research tools, fake interpreter/answer model, fake document retriever/provider, planned LangGraph, and fake Streamlit UI. Coverage includes a cited historical answer, mixed historical/document sources and labeled analysis/assumption output, a deterministic calculation with its definition/period/source IDs, optional-provider failure preserving local evidence, unavailable document evidence without an unsupported number, and rejection of a fake model's invented numeric claim/citation. Marked T029 complete as a test-authoring task; no production code was added.
- **Files created:** `tests/e2e/test_research_question.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T029 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/e2e/test_research_question.py` — 6 failed in 0.72s because `pakfin.tools.research_tools` is not implemented (T032). Tests therefore did not reach graph/UI execution. No passing result is claimed.
- **Remaining problems:** T030–T035 implementations are still pending and needed before the US2 test set can run successfully. No packages were installed and no unrelated tests were changed.
- **Next task:** T030, the first US2 implementation task: add the canonical research request, finding, source-reference, coverage, and answer schemas. Do not proceed beyond T030 without reviewing its requirements and verification results.

### 2026-12-15 — T030 research schemas implemented

- **Completed:** Added typed Pydantic schemas and enums for research requests, findings, answer statuses, data classification, source references, and coverage. The schemas enforce non-empty identities/text, supported enum values, symbol/metric normalization, inclusive ordered `DateRange` reuse, required calculation definitions, source-ID requirements for findings except disclosed assumptions/unavailable items, valid source metadata, positive page numbers, and timezone-aware UTC-normalized request/answer/provenance timestamps. Marked T030 complete after focused and compatibility verification.
- **Files modified:** `src/pakfin/schemas.py` (research schemas/enums); `tests/unit/test_research_schemas.py` (valid calculation fixture now supplies the required definition while the explicit missing-definition rejection case remains); `specs/001-financial-research/tasks.md` (T030 checkbox); and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_research_schemas.py` — 34 passed in 0.10s. `.venv/bin/python -m pytest -q tests/unit/test_market_schema.py tests/unit/test_market_queries.py tests/unit/test_csv_loader.py tests/unit/test_external_data.py` — 41 passed in 1.01s. Initial T023 run was 33 passed/1 failed because the parameterized valid `calculation` case omitted its required calculation definition; the test fixture was corrected without weakening the dedicated invalid-case assertion.
- **Remaining problems:** T031 evidence validation, T032 research tools/model factory, and later US2 tasks remain unimplemented. Their test modules are expected to remain red until their corresponding tasks. No packages were installed.
- **Next task:** T031, implement finding/source validation and citation-ID resolution in `src/pakfin/research/evidence.py`.

### 2026-12-15 — T031 evidence validation implemented

- **Completed:** Added `validate_evidence(answer)` in `src/pakfin/research/evidence.py` to resolve every finding citation against declared sources, reject unknown citations and conflicting duplicate source identities, require verified evidence for factual/calculation/analysis findings, preserve disclosed assumptions and unavailable findings, enforce calculation basis/value/unit/period, and require provider identity plus observation/retrieval timestamps for cited external-market sources. Kept source-support policy in the evidence layer so unsupported findings can be represented by the T030 schema and rejected at validation as required by T024. Marked T031 complete after focused and compatibility tests.
- **Files created:** `src/pakfin/research/__init__.py`, `src/pakfin/research/evidence.py`.
- **Files modified:** `src/pakfin/schemas.py` (moved the source-support rule from model construction into evidence validation so T024 can exercise rejection at the service boundary); `specs/001-financial-research/tasks.md` (T031 checkbox); and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_evidence.py` — 16 passed in 0.06s. `.venv/bin/python -m pytest -q tests/unit/test_research_schemas.py tests/unit/test_market_schema.py tests/unit/test_market_queries.py tests/unit/test_csv_loader.py tests/unit/test_external_data.py` — 75 passed in 0.77s. One initial combined command referenced the removed `test_external_data_boundary.py` path and did not run; rerunning with existing test paths succeeded.
- **Remaining problems:** T032–T035 are unimplemented; US2 is not complete. No packages were installed.
- **Next task:** T032, implement research tools and the provider-neutral model factory.

### 2026-12-15 — T032 research tools and model factory implemented

- **Completed:** Added LangChain tools for exact local PSX lookup through the existing market query service, fakeable document search, and optional external market requests through the existing provider boundary. Tool inputs are schema-validated; outputs preserve observation/source IDs, coverage, provider status, identity, and provenance timestamps. Document/provider failures use safe outcomes without exposing backend exception details. Added a provider-neutral `create_chat_model` wrapper around LangChain `init_chat_model`, reading model/provider/key from `Settings`, rejecting missing configuration before initialization, passing credentials directly, and redacting credential text from initialization errors. Declared bounded `langchain` and `langchain-openai` dependencies required by these interfaces; packages were not installed.
- **Files created:** `src/pakfin/tools/research_tools.py` and `src/pakfin/research/model_factory.py`.
- **Files modified:** `pyproject.toml` (bounded LangChain dependency declarations); `specs/001-financial-research/tasks.md` (T032 checkbox); and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_research_tools.py tests/unit/test_model_factory.py tests/unit/test_config.py tests/unit/test_evidence.py tests/unit/test_research_schemas.py tests/unit/test_market_schema.py tests/unit/test_market_queries.py tests/unit/test_csv_loader.py tests/unit/test_external_data.py` — 111 passed in 1.38s. `git diff --check` passed. Tests use fakes and did not initialize a real provider/model or make network calls.
- **Remaining problems:** T033–T035 are unimplemented; US2 is not complete. The OpenAI integration is declared but was not installed or live-tested. No packages were installed.
- **Next task:** T033, implement the explicit LangGraph research workflow with source routing and evidence-validation handoff.

### 2026-12-15 — T033 LangGraph research workflow implemented

- **Completed:** Added a single explicit `StateGraph` with interpretation, conditional clarification, source collection, evidence validation, answer handoff, and safe failure handling. It routes historical, document, external, and mixed requests to injected T032 tools; converts structured local/provider/document records into source-linked findings; validates the complete candidate before invoking the answer generator; preserves local findings and marks partial answers when optional sources fail; and returns clear unavailable/clarification answers without leaking tool exceptions. Declared bounded `langgraph` dependency. The package was already available in `.venv`, so no dependency installation was needed.
- **Files created:** `src/pakfin/research/graph.py`.
- **Files modified:** `pyproject.toml` (bounded LangGraph dependency); `specs/001-financial-research/tasks.md` (T033 checkbox); and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/integration/test_research_graph.py tests/unit/test_research_tools.py tests/unit/test_model_factory.py tests/unit/test_evidence.py tests/unit/test_research_schemas.py tests/unit/test_config.py tests/unit/test_market_schema.py tests/unit/test_market_queries.py tests/unit/test_csv_loader.py tests/unit/test_external_data.py tests/unit/test_historical_search_flow.py tests/e2e/test_historical_lookup.py` — 133 passed in 5.76s. `git diff --check` passed. No network or live model/provider calls were made.
- **Remaining problems:** T034 answer formatting and final answer validation, and T035 UI integration, remain unimplemented. US2 is not complete. No packages were installed.
- **Next task:** T034, implement evidence-grounded answer formatting and reject citations or claims unsupported by validated findings.

### 2026-12-15 — T034 evidence-grounded answer formatting implemented

- **Completed:** Added `format_research_answer(answer)` as the final display gate. It reuses the T031 evidence validator, resolves all citation IDs, withholds nonverified factual/calculation/analysis findings, reports withheld conflicting or incomplete evidence as a limitation, and suppresses numeric summary content that cannot be matched to validated findings. It renders distinct fact, calculation, analysis, assumption, and unavailable sections; source IDs, source identities/references, observation/publication/retrieval dates, calculation definitions/units/periods, historical/live labels, coverage gaps, unavailable items, and limitations. The graph's established structured `ResearchAnswer` handoff remains unchanged; the formatter consumes that structure before display.
- **Files created:** `src/pakfin/research/answer.py`.
- **Files modified:** `specs/001-financial-research/tasks.md` (T034 checkbox) and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/unit/test_answer.py tests/unit/test_evidence.py tests/unit/test_research_schemas.py tests/unit/test_research_tools.py tests/unit/test_model_factory.py tests/integration/test_research_graph.py tests/unit/test_config.py tests/unit/test_market_schema.py tests/unit/test_market_queries.py tests/unit/test_csv_loader.py tests/unit/test_external_data.py` — 126 passed in 4.32s. No packages were installed.
- **Remaining problems:** T035 research UI integration remains unimplemented; US2 is not complete.
- **Next task:** T035, connect the natural-language research interaction to the graph and render its structured answer through the evidence-grounded formatter.

### 2026-12-15 — T035 research UI integration implemented

- **Completed:** Added `render_research_ui(st, graph)` to submit the natural-language question unchanged to the injected LangGraph workflow, render its structured answer through `format_research_answer`, and safely report empty input, missing configuration, malformed responses, graph failures, or failed answer validation. Updated `streamlit_app.py` with separate research and historical-price tabs; it assembles the existing model, tools, evidence validator, and graph when model configuration is available, while retaining local historical search when it is not. Document retrieval is explicitly unavailable until a retriever is configured. Declared the existing Streamlit UI runtime as a bounded project dependency.
- **Files modified:** `src/pakfin/ui/views.py` (research renderer); `streamlit_app.py` (graph assembly and tab navigation); `pyproject.toml` (Streamlit dependency); `specs/001-financial-research/tasks.md` (T035 checkbox); and `history.md`.
- **Tests executed and results:** `.venv/bin/python -m pytest -q tests/integration/test_research_ui.py tests/unit/test_answer.py tests/unit/test_evidence.py tests/unit/test_research_schemas.py tests/unit/test_research_tools.py tests/unit/test_model_factory.py tests/integration/test_research_graph.py tests/integration/test_historical_search_ui.py tests/unit/test_historical_search_flow.py tests/e2e/test_historical_lookup.py tests/unit/test_market_queries.py tests/unit/test_csv_loader.py` — 113 passed in 4.96s. `streamlit_app` imported successfully; `git diff --check` passed.
- **Runtime verification:** An actual Streamlit server smoke test was not possible because Streamlit is not installed in `.venv`. Its dependency is declared but no packages were installed. The research UI was verified with the existing Streamlit-compatible test double. No real model/provider was configured or called.
- **Remaining problems:** Complete a US2 story-level acceptance review; the model provider and document retriever remain optional/unconfigured in this environment. No further task was started.
- **Next step:** Review US2 implementation against its acceptance scenarios and run the complete US2 workflow with controlled fakes before moving to another user story.

### 2026-12-15 — US2 final acceptance review

- **Review scope:** Re-read this history, all task definitions, the full feature specification and US2 acceptance scenarios, research data model and answer contract, implementation plan, project constitution, configuration example, and actual schemas/evidence/tools/graph/formatter/UI/entrypoint. Ran the Spec-Kit prerequisite check successfully; `.specify/extensions.yml` is absent, so there were no analysis hooks to run.
- **Verified complete with controlled tests:** Historical question routing and fixture lookup; document and mixed-source routing through fake retrievers; source-ID resolution and rejection of invented citations; clear separation/rendering of facts, analysis, assumptions, calculations, source references/dates, coverage, and limitations; clarification branch; unavailable-source and tool failure handling; retention of local evidence when a fake optional provider fails; US1 historical UI/query tests; and an explicit no-personalized-advice response for the specified US2 acceptance scenario. The final test suite is evidence for these tested cases, not all specification outcomes.
- **Acceptance gaps:** Actual Streamlit runtime/browser behavior is unverified because `streamlit` is not installed. No model is configured and `langchain-openai` is not installed, so natural-language interpretation against a real model and configured app launch were not exercised. The default app deliberately supplies an unavailable document retriever; actual document search requires the US4 retriever/corpus. No production financial-data provider is selected. Evidence validation resolves citations and checks status/basic provenance but does not yet establish semantic relevance, requested-period alignment, or document evidence completeness required by FR-010. Provider fallback depends on the interpreter requesting the external source; freshness-based routing was not demonstrated. The configured answer composer reuses validated claims but does not produce trend analysis or compute new research calculations. The performance, usability, 20/50/100-case success thresholds, and protected-data hash checks were not measured in this acceptance pass.
- **Acceptance disposition:** US2 is not ready for a live/user-facing demonstration. The fake-backed workflow is suitable for automated/demo-harness review; a live demonstration needs the declared runtime/model dependencies installed, model configuration, and a real or suitably staged document retriever if document scenarios are shown. FR-010 relevance/freshness completeness and production routing/calculation behavior need implementation or explicit acceptance as limitations before declaring US2 finished.
- **Defects found and fixed during review:** Date-only source timestamps now round-trip from JSON; document evidence retains its supplied citation ID/title/reference; T032 tools retain their validated invocation records; UI display filters invalid model findings while preserving valid findings and marking the answer partial/unavailable; safe source failures include request context; and the graph returns the specified investment-advice disclaimer. Added a graph regression test for the advice scenario. No acceptance tests were weakened.
- **Files modified:** `src/pakfin/schemas.py`, `src/pakfin/tools/research_tools.py`, `src/pakfin/research/graph.py`, `src/pakfin/research/answer.py`, `src/pakfin/ui/views.py`, `streamlit_app.py`, `tests/integration/test_research_graph.py`, and `history.md`. No task checkboxes changed.
- **Tests executed and results:** Initial full-suite run exposed 6 end-to-end failures (157 passed); subsequent focused US2 run passed 22 tests after the first fixes, and the final `.venv/bin/python -m pytest -q` run passed **164 tests in 5.99s**. `git diff --check` passed. Runtime dependency check: `langchain 1.5.2` and `langgraph 1.2.25` are installed; `streamlit` and `langchain-openai` are not. No packages were installed.
- **Next step:** Close or formally accept the listed US2 gaps and perform a configured runtime demonstration/acceptance run. Do not begin US3/US4 based solely on the checked T030–T035 tasks.

### 2026-12-16 — US2 acceptance status reconfirmed

- **Review scope:** Re-read `history.md`, all US2 task definitions in `tasks.md`, the complete feature specification (including all US2 acceptance scenarios and FR-001–FR-020), and the current schemas, research graph, evidence validator, answer formatter, UI, app entrypoint, tests, and dependency declarations. No US3/US4 work was started.
- **Requirement status:** Complete for US2-tested scope: FR-001 natural-language question submission through the tested UI boundary; FR-002/FR-003 local historical retrieval and coverage in the tested flow; FR-004/FR-008 traceable findings, unsupported claim/citation rejection, and fact/analysis/assumption separation; FR-006/FR-015 clear unavailable/failure messaging; FR-007/FR-017 source provenance and historical/live labeling; FR-019 tested clarification branch; FR-020 explicit no-guarantee/no-personalized-advice response. Partial or unverified: FR-005 freshness-triggered optional-source selection is not guaranteed by the current interpreter-driven routing; FR-009/FR-014 document use/reporting is verified only with a fake retriever and there is no configured corpus; FR-010 checks citation identity/status/basic provenance but not semantic relevance, requested-period alignment, or complete document evidence; FR-011 answer labels exist but supported trend analysis is not independently established; FR-013 validates a supplied calculation definition but does not provide a trusted calculation engine; FR-016/ NFR-009 protected-file byte hashes were not checked in this pass; FR-018 actual browser runtime was not launched, and comparison/chart requirements belong to later story work. FR-012 is outside US2 and remains unverified here. NFR/SC benchmark thresholds (latency, usability, curated 20/50/100-case success rates) remain unmeasured. These statuses are deliberately not inferred from checked task boxes.
- **US2 scenarios:** (1) locally supported historical answer: complete in fixture-backed E2E; (2) document answer with location: complete with fake document source only, real corpus/retriever unverified; (3) insufficient/conflicting evidence: partial, unknown citations and unavailable evidence are tested, but broad conflict/relevance policy is incomplete; (4) fact/interpretation/assumption display: complete in formatter/UI tests; (5) ambiguity/missing evidence: complete for tested clarification and unavailable paths; (6) guaranteed return/personalized instruction: complete in graph regression test.
- **Verification run:** `.venv/bin/python -m pytest -q` — **164 passed in 3.01s**. `git diff --check` — passed. Existing `.venv` package probe: `langchain` and `langgraph` available; `streamlit` and `langchain_openai` missing. No package was installed. Because Streamlit is missing, no actual server/browser smoke test was run; UI tests use a compatible test double and import checks are not runtime acceptance.
- **Acceptance disposition:** US2 is **not ready to declare finished** against the full requirements, and is not ready for a live application demonstration. The automated fake-backed paths are demo-harness ready. Remaining gaps include a configured Streamlit/model runtime, real document retrieval when demonstrating document questions, stronger relevance/freshness/completeness validation and automatic optional-source routing, and an independently verified calculation/trend path. No additional code defect was confirmed in this reconfirmation, so no implementation changes were made.
- **Files modified:** `history.md` only in this reconfirmation. No packages were installed and no tests were weakened.
- **Next step:** Resolve the listed US2 acceptance gaps or explicitly narrow/accept the product scope before declaring US2 finished. Do not start another user story as part of this review.

### 2026-12-16 — Live runtime preparation inspection

- **Inspection findings:** `pyproject.toml` declares Streamlit (`streamlit>=1.40,<2`), LangChain, LangGraph, and `langchain-openai` as runtime dependencies; pytest is in the `dev` extra. The existing `.venv` inspection for the acceptance review found Streamlit and `langchain_openai` missing while LangChain/LangGraph were available. To make the current environment match declared runtime dependencies, the applicable install command is `.venv/bin/python -m pip install -e .`; no install was run for this inspection. For the configured OpenAI model path, `langchain-openai` is the required provider integration package, with `PAKFIN_CHAT_MODEL`, `PAKFIN_CHAT_MODEL_PROVIDER=openai`, and `PAKFIN_LLM_API_KEY` required by the current model factory. `streamlit run streamlit_app.py` is the entrypoint command once the runtime dependency is installed.
- **Document status:** The app assembles `_UnavailableDocumentRetriever`, whose `search` always raises; no production document index/retriever is connected. `PAKFIN_FINANCIAL_DOCUMENTS_DIR`, `PAKFIN_VECTOR_STORE_DIR`, and `PAKFIN_EMBEDDING_MODEL` are documented/configurable settings but do not activate retrieval. The root `ingest.py` is a legacy indexer for monthly PSX market summaries, not a document retriever for financial reports and is not connected to the research graph.
- **Configuration file:** `.env.example` lists the model variables and data/document path settings with blank values. It documents names, not a selected model, credentials, configured provider, corpus, or working retriever. Financial-data provider settings are optional and currently have no concrete provider adapter wired into the app.
- **Scope and files:** Inspection only; no packages installed and no production source, tests, or dependency declarations changed. `history.md` updated with verified runtime preparation findings. Note: README's technology/runtime section is stale relative to the current `pyproject.toml` and US2 implementation; it says Streamlit is undeclared and US2 is not implemented.
- **Next step:** After the user authorizes dependency installation and supplies model-provider configuration, install the declared project runtime dependencies, verify the actual app launch, then implement/configure a real document retriever and corpus as a separately scoped step before demonstrating document questions.

### 2026-12-16 — Runtime dependency installation and test preparation

- **Dependencies installed:** Authorized `.venv/bin/python -m pip install -e .` completed successfully. The four requested imports (`streamlit`, `langchain`, `langchain_openai`, `langgraph`) all resolve. The project declares every package needed for its current runtime; no dependency declarations changed.
- **Model configuration:** `.env.example` now gives the requested OpenAI testing values (`openai`, `gpt-4.1-nano`, and the placeholder `your_openai_api_key_here`), with no real credential. `.env` is ignored by `.gitignore` and exists locally; its contents were not read, displayed, or changed. A temporary settings file with a dummy test credential verified that the settings loader passes the expected provider/model/key into the model factory. No OpenAI API request was made. Research UI now gives a clear message directing users to set those three variables when model/workflow configuration is unavailable.
- **Application startup:** `.venv/bin/streamlit run streamlit_app.py` started successfully and loaded the local dataset (37,168 accepted rows; 13 excluded/duplicate issues). A second launch with all three chat settings blank also returned HTTP 200, confirming missing credentials do not block server startup. No research request/API call was made.
- **UI verification:** Browser access host was unavailable, so neither tab was visually inspected in a browser. Historical-search and financial-research tab rendering therefore remain unverified in the actual browser runtime. Streamlit server startup and local HTTP response are verified; existing automated UI tests use a Streamlit-compatible test double. The missing-configuration error wording is implemented but was not browser-verified.
- **Tests executed:** `.venv/bin/python -m pytest -q` — 164 passed in 2.02s. `git diff --check` — passed. `git check-ignore -v .env` confirmed `.env` is excluded by `.gitignore`.
- **Files changed for this session:** `.env.example`, `src/pakfin/ui/views.py`, and this history entry. No dependency declarations or architecture changed. Streamlit also generated environment-specific skill symlinks under `.agents/skills/` and `.claude/skills/` during startup; they are untracked local artifacts.
- **Remaining limitations:** Browser-based inspection of both tabs remains outstanding. A document retriever/corpus is still not configured as recorded in the prior review. The API key was not validated against OpenAI; live model functionality remains unverified until the user supplies a valid local key and chooses to make a research request.
- **Next step:** User can add/confirm a valid OpenAI API key locally and then run an AI research request. Browser tab verification can be repeated when a browser access host is available.

### 2026-12-16 — OpenAI configuration error diagnosis

- **Configuration loading:** `Settings` uses `env_file=".env"`; running from the project root automatically loads the root `.env`. The local file's variable-name check found `OPENAI_API_KEY` only. No values were printed. The three required `PAKFIN_CHAT_MODEL_PROVIDER`, `PAKFIN_CHAT_MODEL`, and `PAKFIN_LLM_API_KEY` variables are absent from that file and were absent from the process environment. Consequently, `get_settings()` returns `None` for provider, model, and LLM key.
- **Exact cause:** `create_chat_model()` stops before calling LangChain because the model/provider/key are missing. The OpenAI key is currently named `OPENAI_API_KEY`, while PakFin reads `PAKFIN_LLM_API_KEY`; the model and provider settings also need to be added. This is a local configuration mismatch, not evidence that the key is invalid.
- **Model compatibility and API use:** With temporary settings and a dummy key, `create_chat_model()` constructed a `ChatOpenAI` instance for `gpt-4.1-nano`, and the app's Pydantic structured-output configuration succeeded. This does not validate the actual key and made no API request. A provider cannot confirm credential validity until an actual request is sent; that check was intentionally not made.
- **Error distinction:** The app previously used a single startup message mentioning both missing and invalid credentials whenever graph construction failed. The factory checks for a nonempty key but does not validate it. Invalid credentials would surface during a request through the workflow error path. Updated the UI wording to ask users to check settings/model integration and state that key validation occurs when a request is sent.
- **Files modified:** `src/pakfin/ui/views.py` (more accurate configuration guidance), `tests/integration/test_research_ui.py` (focused regression test), and `history.md` (this record). No architecture or dependency changes.
- **Tests:** `.venv/bin/python -m pytest -q tests/unit/test_model_factory.py tests/unit/test_config.py tests/integration/test_research_ui.py` — **18 passed in 0.77s**. `git diff --check` — passed.
- **Required local fix:** Set `PAKFIN_CHAT_MODEL_PROVIDER=openai`, `PAKFIN_CHAT_MODEL=gpt-4.1-nano`, and `PAKFIN_LLM_API_KEY` to the existing key in the local `.env`. Do not share the key. A live request is needed only if the user wants to verify that OpenAI accepts the key.

### 2026-12-16 — OpenAI settings compatibility and live request check

- **Configuration fix:** Added `OPENAI_API_KEY` as a fallback for `PAKFIN_LLM_API_KEY`, with the PakFin-prefixed setting canonical. If both are present with different values, configuration emits a warning that names the variables and precedence but contains no value. Added regression coverage for fallback, conflict precedence, and secret-safe representations. Appended only the missing nonsecret `PAKFIN_CHAT_MODEL_PROVIDER=openai` and `PAKFIN_CHAT_MODEL=gpt-4.1-nano` settings to the root `.env`; the existing key line was left intact. `.env` remains ignored by Git. Updated `.env.example` with placeholders and a comment explaining the fallback; it contains no credential.
- **Environment verification:** From the project root, `.venv` Settings loaded provider `openai`, model `gpt-4.1-nano`, and a nonempty API key via the existing `OPENAI_API_KEY` fallback. Only presence and nonsecret values were reported.
- **Model and live API result:** `create_chat_model()` initialized `ChatOpenAI` for `gpt-4.1-nano` without a request. One authorized minimal request was sent; OpenAI returned HTTP 404 (model not found or unavailable to this account). The key was not printed or logged. This is not a successful connection and does not establish whether account access or model availability is the cause; no authentication (401), rate-limit/billing (429), or network error was returned.
- **Research workflow:** Not run against the live model because the minimal request failed. Existing automated tests cover the graph, evidence validator, and formatter with controlled fakes; no live-source response or AI-generated research answer is claimed.
- **Files changed:** `src/pakfin/config.py`, `src/pakfin/ui/views.py`, `tests/unit/test_config.py`, `tests/integration/test_research_ui.py`, and this history entry. The local ignored `.env` received the two missing nonsecret settings. No architecture or dependency change was made.
- **Tests:** `.venv/bin/python -m pytest -q tests/unit/test_config.py tests/unit/test_model_factory.py tests/integration/test_research_ui.py` — **20 passed in 0.82s**. `.venv/bin/python -m pytest -q` — **167 passed in 2.35s**. `git diff --check` — passed. Credential-pattern scan of tracked and nonignored source files found no matches; `.env` is ignored.
- **Remaining issue:** The account/model combination did not serve the requested `gpt-4.1-nano` call (HTTP 404). A successful request and live PakFin research workflow remain unverified until the model is available to this account or a supported model is configured.

### 2026-12-16 — Available OpenAI model selected and structured output verified

- **Original 404 finding:** Current official OpenAI model documentation marks `gpt-4.1-nano` as shut down. The authenticated account model-list response also omitted `gpt-4.1-nano`; this establishes the model's unavailability as the cause of its HTTP 404, rather than a missing/invalid-key failure.
- **Candidate selection:** The account model list included `gpt-6-luna`, `gpt-5.4-nano`, `gpt-5.4-mini`, and `gpt-4o-mini`. Official current model docs describe GPT-6 Luna as a cost-efficient model, list Structured Outputs and Chat Completions support, and price it at $0.10/1M input tokens and $0.50/1M output tokens. Selected `gpt-6-luna` as the lowest-cost listed, current candidate among those checked.
- **Configuration update:** Changed only `PAKFIN_CHAT_MODEL` in local ignored `.env` to `gpt-6-luna`. The existing key and other `.env` lines were preserved. Updated `.env.example` and README model references; no credential was added to tracked files.
- **Real request and structured output:** Sent one minimal real request using `create_chat_model()` and the app's existing `_ResearchInterpretation` schema. It succeeded and returned a typed `_ResearchInterpretation` with `historical_prices` intent and `historical_market` source requirement. No key or response contents beyond these nonsecret fields were logged.
- **Research workflow:** The requested full MEBL research workflow was not run, as instructed. Local price retrieval, full graph evidence validation, final answer formatting, and rendered sources/limitations therefore remain unverified against the live model.
- **Tests and checks:** `.venv/bin/python -m pytest -q tests/unit/test_model_factory.py tests/unit/test_config.py` — 12 passed. `.venv/bin/python -m pytest -q` — **167 passed in 2.07s**. `git diff --check` passed.
- **Remaining limitation:** GPT-6 Luna is listed and its structured-output capability was verified for the app's schema. The full research question was deliberately not exercised, and document retrieval/external provider availability remains unchanged.

### 2026-12-16 — Live MEBL historical research workflow verification

- **Question submitted:** “Analyze the historical performance of MEBL using available PSX data. Show important trends, supporting evidence, and limitations.” The configured model was `gpt-6-luna`; credentials were not printed or included in outputs.
- **Initial failure and confirmed cause:** The first Streamlit form submission reached the research graph, but its interpretation omitted a date range. The historical lookup tool requires `start_date` and `end_date`, so it returned a validation error and the UI displayed unavailable information. The graph now supplies the local dataset's source period when a historical request has no explicit period. A focused regression test verifies the dates passed to the tool and the period recorded as requested coverage.
- **Live workflow result:** Re-submitted the question through Streamlit's `AppTest` form harness after the fix. The configured model interpreted the question, the graph retrieved MEBL historical rows from the local PSX CSV, and the evidence validator accepted the retrieved findings before answer composition. The answer-generation model received the validated findings, source references, coverage, unavailable items, and limitations; the UI then ran its final citation/evidence validation and formatter. Result: complete status, no Streamlit exceptions/errors/warnings, verified facts, a qualitative historical trend analysis, coverage, limitations, and source references rendered. No unsupported numerical analysis claim or invented citation was accepted by the composition boundary. The dataset loader reported 37,168 accepted rows and 13 excluded/duplicate issues.
- **Display and source scope:** The formatter labels trend interpretation under “Analysis”; it does not create an “Assumptions” section when there are no assumption findings. The returned answer was classified as historical. No real document retriever/corpus or external financial-data provider is configured, and neither was represented as a source in this historical-data answer. This result is not live market data or a verified investment recommendation.
- **Browser status:** The local Streamlit server started, but the browser access host was unavailable, so no visual browser inspection is claimed. The actual Streamlit form code was exercised with `AppTest`; the historical-search tab code also executes as part of the app, but browser interaction with that tab remains unverified.
- **Regression coverage:** Added a graph test for the default historical period and answer-composition tests confirming that the model prompt includes validated evidence, invalid citations/numeric claims are filtered, the formatter displays facts/analysis/coverage/sources/limitations, and synthesis failure preserves facts without exposing exception details.
- **Tests and checks:** Focused graph/synthesis/UI suite — **20 passed**. Full `.venv/bin/python -m pytest -q` — **170 passed in 2.75s**. `git diff --check` — passed.
- **Files changed for this verification:** `src/pakfin/research/graph.py`, `streamlit_app.py`, `tests/integration/test_research_graph.py`, new `tests/unit/test_answer_composition.py`, and this history entry. No commit or push was made.
- **Remaining limitations:** Browser visual verification is pending. The answer formatter currently has no “Assumptions” section unless assumption findings exist. Trend analysis is model-generated and citation/evidence/numeric screened, but semantic relevance/completeness is not independently proven. Document retrieval and external financial data remain unavailable. The dataset contains excluded/duplicate issues and its coverage is historical only.

## Update rules

For each meaningful development session, update the verified project status and record the completed task/story, files created/modified/deleted, tests actually run and their results, remaining problems, and the next task. Distinguish specification/checklist status from implemented and tested behavior. Never mark a task complete without implementation evidence and verification.

## Start-of-session workflow

At the start of each development session, read this file and `specs/001-financial-research/tasks.md`, then review the relevant specification and inspect only code related to the next task. Verify current implementation before editing. Preserve existing work, follow the specification, and avoid unrelated changes.

---

## 2026-12-17 Mid-Term Module 2 completion

### Changes

- Cleanup: deleted `luck.csv`, `.env.save`, `.envnano`, and the accidental empty nested `PakFin/` git-only directory.
- Dependencies: added `langchain-chroma`, `langchain-huggingface`, `sentence-transformers`, and `langsmith` to `pyproject.toml`.
- RAG: `ingest.py` now uses `Settings.vector_store_dir`; built real ChromaDB collection `psx_monthly_summaries` with 1,769 monthly summaries from `data/psx_5year_data.csv`.
- RAG: added `src/pakfin/retrieval/ChromaDocumentRetriever.py` with `.search(question, symbols, date_range)` and wired it into `build_configured_research_graph()` in `streamlit_app.py` (replaced unavailable retriever).
- Memory: compiled LangGraph with `MemorySaver` and session `thread_id`; added Streamlit session chat history and JSON long-term memory (`data/long_term_memory.json`) with sidebar controls for watched symbols and past findings.
- Multi-agent/reflection: labeled Planner → Researcher/Retriever → Critic/Fact-Checker → Synthesizer nodes and added one retry loop when evidence validation fails (`max_retries=1`).
- Observability: added `src/pakfin/observability.py` callback handler (latency, model/tool/chain calls, tool names, agent steps, token usage when available), UI expander, and optional LangSmith env placeholders in `.env.example`.
- Evaluation: added `eval.py`, `eval_results.json`, and `eval_summary.md` using live graph + ChromaDB retriever and LLM-as-judge scoring.
- Documentation: synced `README.md` with implemented/verified functionality, evaluation table, and honest limitations.

### Verified results

- `.venv/bin/python -m pytest -q`: **170 passed, 1 warning in 3.90s**.
- ChromaDB ingestion: `Done! Stored 1769 monthly summaries in chroma_documents.`; collection count verified as 1,769.
- Live document search query returned real ChromaDB chunk `psx_monthly:HBL:2024-01` with text `Stock HBL in 2024-01: Open 110.83, Close 111.18, ...`.
- End-to-end smoke test: status `complete`, 23 source references, 24 findings, trace captured (16.07s, 2 model calls, tool `historical_price_lookup`), long-term memory saved watched symbols `['ENGRO','HBL']` and 1 past finding with status `complete`.
- Live eval (`eval.py`): 8/8 scored. Averages: Retrieval Relevance **2.125**, Faithfulness **4.25**, Answer Relevance **3.0**, Avg Latency **5.556s**.
- Streamlit launch verified: server started on port 8599 with local URL printed, then stopped cleanly.

- Final `financial_document_search` tool verification: `chunks=1`, `first_source_id=psx_monthly:HBL:2024-01`, text `Stock HBL in 2024-01: Open 110.83, Close 111.18, ...`.
- Final Chroma+memory+observability smoke (question: “Search financial documents for HBL monthly price summary in January 2024.”): status `complete`, source_count 24, document_sources 1, latency 26.105s, model_calls 2, tools `['historical_price_lookup', 'historical_price_lookup', 'financial_document_search', 'financial_document_search']`, long_term_findings 1.
- Final pytest re-run after documentation: `170 passed, 1 warning in 3.99s`.

## 2026-12-17 — Free live market feed and deterministic signals

### Changes

- Added dependency `yfinance>=1,<2` to `pyproject.toml`; installed environment already had yfinance 1.8.0.
- Added `src/pakfin/providers/live_market.py` with no-key yfinance fetch, gold aliases (`gold`/`XAU`/`GC=F`), PSX `.KA` heuristic, explicit global tickers, optional `PKR=X` conversion for gold, JSON cache in `data/cache/`, and cache fallback with structured error info.
- Added `src/pakfin/analysis/signals.py` with deterministic SMA20/SMA50, Wilder RSI14, 30-day support/resistance, trend/rule-based signal, reasons, and the required disclaimer.
- Added tests covering ticker aliases, bullish/bearish/sideways/overbought signal paths, and cache fallback.

### Verified results

- `.venv/bin/python -m pytest -q`: **176 passed, 1 warning in 12.25s**.
- Live gold (`GC=F`, source `yfinance_live`, as of 2026-12-17): latest close 3721.0, previous close 3638.800048828125, daily change 2.259%, PKR/XAU approx 1026586.7445, SMA20 3688.875, SMA50 3902.82, RSI14 45.9494, support 3425.2, resistance 4157.7002, trend Sideways, signal HOLD / NEUTRAL.
- Live HBL (`HBL.KA`, source `yfinance_live`, as of 2026-12-16): latest close 287.8599853515625, previous close 287.1700134277344, daily change 0.2403%, SMA20 297.0375, SMA50 295.9408, RSI14 38.5892, support 280.26, resistance 318.99, trend Sideways, signal HOLD / NEUTRAL.
- No Streamlit UI, protected CSV, or `.env` files were changed.

## 2026-12-17 — Step 2 live signal wiring

### Changes

- Added `live_market_signal` to `src/pakfin/tools/research_tools.py` with injectable fetcher/signal computer, normalized structured output, and safe unavailable payloads.
- Wired `live_market_signal` into `src/pakfin/research/graph.py`: source routing for gold/XAU/live prices/support/resistance/RSI/moving averages/technical signals, ticker-not-in-CSV detection via `known_symbols`, tool payloads, source labels, and evidence findings for exact market metrics, trend/signal, reasons, source provenance, and disclaimer notes.
- Made minimal `streamlit_app.py` wiring only: added `live_market_signal` and `live_market_symbol` to the structured interpreter, passed `known_symbols=dataset.symbols`, and upgraded the synthesis prompt for grounded analyst-style Markdown with exact values, single-source analysis when needed, and the not-financial-advice disclaimer.
- Added `## Key Metrics` rendering in `src/pakfin/research/answer.py` from validated live findings only.
- Added unit/integration coverage for the live tool, gold/HBL/unknown-ticker routing, and live answer rendering.

### Verified results

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **182 passed, 1 warning in 2.61s**.
- Gold smoke question: “What is the current gold price, support/resistance, RSI, and rule-based signal right now?” Tools used: `['live_market_signal', 'live_market_signal', 'external_market_lookup', 'external_market_lookup']`. Result status `partial`; source `live_market:GC=F:2026-12-17`; Key Metrics excerpt: “Latest close: 3731.3999 USD”, “RSI14: 46.6958 index”, “30-day support: 3425.2 USD”, “30-day resistance: 4157.7002 USD”, “Trend / signal: Rule-based trend is Sideways and signal is HOLD / NEUTRAL for GC=F.”
- HBL smoke question: “Analyze HBL stock with current price levels, trend, and historical context.” Tools used: `['historical_price_lookup', 'historical_price_lookup', 'live_market_signal', 'live_market_signal', 'external_market_lookup', 'external_market_lookup']`. Result status `partial`; Key Metrics excerpt: “Latest close: 287.86 PKR”, “RSI14: 38.5892 index”, “30-day support: 280.26 PKR”, “30-day resistance: 318.99 PKR”, “Trend / signal: Rule-based trend is Sideways and signal is HOLD / NEUTRAL for HBL.KA.”
- No protected CSV or `.env` files were changed, and no full Streamlit/UI redesign was attempted.

## 2026-12-17 — Step 3 presentation-ready Streamlit UI

### Changes

- Updated the app header to PakFin with the requested concise subtitle and kept the two-tab layout as AI Research Assistant and Historical Price Explorer.
- Reworked the assistant view with a compact gold (`GC=F`) and watched PSX symbol snapshot (default HBL), latest close, 30-day support/resistance, RSI14, signal, cache/offline messaging, and educational disclaimer.
- Added three demo starter prompts, Streamlit chat input/history, persistent LangGraph `thread_id`, and a New Chat Session control. Kept Run Trace & Observability collapsed below each latest answer.
- Cleaned long-term memory controls for adding/removing watched symbols and viewing saved findings. Historical CSV search remains local-first and retains provider fallback labels.
- API/cache failures show concise UI messages without raw tracebacks.

### Verified results

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **182 passed, 1 warning in 3.37s** (existing ChromaDB `asyncio.iscoroutinefunction` deprecation warning).
- Streamlit startup smoke: `.venv/bin/streamlit run streamlit_app.py --server.headless true --server.port 8765` started successfully and printed `Local URL: http://localhost:8765`; terminated cleanly by the 18-second smoke timeout (`Stopping...`, exit 124).
- Files modified: `streamlit_app.py`, `src/pakfin/ui/views.py`, and `history.md`. `data/psx_5year_data.csv` and `.env` were not modified.

## 2026-12-17 — Chat UI crash, memory isolation, and clean conversation layout

- Fixed the `summary` NameError by restoring session-history and long-term-memory recording inside `_record_turn`; removed the misplaced market-snapshot code. Rebuilt the default screen as a centered, minimal chat with subdued prompt chips, message bubbles, bottom chat input, compact session/watchlist/saved-findings sidebar, and a quiet historical-data tab. Removed the top-of-chat market dashboard. Replies now show the grounded conversational summary and at most the single latest-close fact needed for context; source IDs and tool/latency/model details live in a collapsed Sources & Trace expander.
- Added `PAKFIN_LONG_TERM_MEMORY_PATH` support and an autouse pytest fixture that redirects all tests to a `tmp_path` memory file. Removed polluted findings from the real `data/long_term_memory.json`; it now has an empty `past_findings` list and no ABC/test/fixture markers. No change to `.env` or the PSX CSV.
- Render check: Streamlit `AppTest` for `streamlit_app.py` — **zero exceptions**; tabs rendered as `Chat` and `Historical Price Explorer`.
- Tests: `PYTHONPATH=src .venv/bin/python -m pytest -q` — **182 passed, 1 warning in 3.12s** (existing ChromaDB coroutine deprecation warning). The real long-term memory remained clean after the suite.
- Live query: “What is the current gold price and should I watch it?” — OpenAI synthesis used live yfinance data. UI reply: “GC=F’s rule-based reading is Sideways with a HOLD / NEUTRAL signal; evidence is limited to the live yfinance feed, with no validated external result, and is for educational/research use only—not financial advice.\n\nGC=F latest close was 3732.8999.” Signal inputs included close 3732.8999 USD (2026-12-17), support 3425.2, resistance 4157.7002, RSI14 46.8018. Trace: 11.903s, 2 model calls, `live_market_signal` and `external_market_lookup`.
- Live query: “Tell me about HBL stock” — OpenAI synthesis used historical lookup and Chroma monthly summaries. UI reply: “HBL’s supplied monthly snapshots are mixed, with gains in some months offset by declines in others; daily price data runs through 2026-12-07. The evidence contains no company fundamentals, news, or forecasts.” Trace: 26.451s, 2 model calls, `historical_price_lookup` and `financial_document_search`.

## 2026-12-18 — Gemini-inspired theme, resource caching, and real progress updates

- Added the bright light theme and custom centered gradient PakFin greeting, blue/violet starter chips, soft user bubbles, rounded chat input, and light sidebar styles. Kept Chat as the default tab and Historical Price Explorer as the quiet secondary tab.
- Added process-level Streamlit resource caches for the validated PSX dataset, Chroma retriever/embedding model, and configured LangGraph/OpenAI workflow. Each session still uses its own UUID `thread_id` with the shared `MemorySaver` checkpointer.
- Added real graph `stream_mode="updates"` node progress and callback-driven model/tool updates in `st.status`; the widget completes with measured latency and collapses above the assistant response. No timers or simulated steps.
- Verification: `PYTHONPATH=src .venv/bin/python -m pytest -q` — **182 passed, 1 warning** (existing ChromaDB coroutine deprecation). AppTest initial load — **0 exceptions**, Chat and Historical Price Explorer both present. Real cached workflow run reused the same dataset, retriever, and graph instances. Cold RAG query “What does the HBL monthly summary say for January 2024?” called `financial_document_search` twice; OpenAI summary: “HBL’s monthly trend was up in January 2024, with a +0.32% change; evidence is limited to this month’s summary.” (16.6s, 2 model calls). Follow-up “What is the current gold price and support/resistance?” called `live_market_signal` and `external_market_lookup`, and progress included the live yfinance step (10.2s, 2 model calls). Long-term memory remained free of ABC/test entries.

## 2026-12-18 — ai-actions chat controls

- Added right-aligned blue user bubbles and white assistant cards with circular avatars, plus a compact action row beneath every assistant response: Retry reuses its prompt/thread, Like and Dislike update session state and persist to long-term feedback, and Copy uses the browser clipboard.
- Kept the cached dataset, Chroma retriever/embedding model, and workflow; retained callback/node-driven `st.status` progress and collapsed Sources & Trace beneath message actions.
- Verification: full pytest — **182 passed, 1 warning** (existing ChromaDB deprecation); AppTest initial render — **0 exceptions**, Chat and Historical Price Explorer tabs present. AppTest with a saved message — **0 exceptions**, Retry/Like/Dislike controls rendered. `data/long_term_memory.json` remained free of ABC entries.

## 2026-12-18 — Option 2: FastAPI backend + Next.js/Tailwind/shadcn-style `ai-actions` frontend

### Created / modified files

- Created `api.py`: FastAPI app with CORS for `http://localhost:3000`, one-time startup loading of the PSX dataset, ChromaDB retriever/embedding model, shared `MemorySaver` checkpointer, and configured LangGraph workflow. Endpoints: `GET /api/health`, `POST /api/chat` (thread-scoped short-term memory, observability callback, grounded Markdown answer, saves valid findings to long-term memory), `GET /api/memory`, `POST /api/memory/symbols`, `DELETE /api/memory/symbols/{symbol}`, `POST /api/memory/feedback`.
- Modified `pyproject.toml`: added `fastapi` and `uvicorn[standard]` dependencies (installed into `.venv`).
- Modified `src/pakfin/retrieval/chroma_retriever.py`: added `count()` for health reporting.
- Created Next.js App Router + TypeScript + Tailwind project in `frontend/` with `lucide-react`, `clsx`, `tailwind-merge`, `react-markdown`, `remark-gfm`.
- Created `frontend/src/components/ui/actions.tsx`, `conversation.tsx`, `message.tsx`, `ai-actions.tsx`, and `frontend/src/lib/utils.ts`.
- Replaced `frontend/src/app/page.tsx`, `layout.tsx`, `globals.css` with the Gemini-inspired light chat UI: greeting, starter chips, thread-scoped chat, progress card, Markdown assistant messages, working Retry/Like/Dislike/Copy/Share, collapsible Sources & Trace, and compact sidebar with New Chat, Watched Symbols, and Saved Findings.
- Left `streamlit_app.py`, `src/pakfin/`, `data/psx_5year_data.csv`, and `.env` intact.

### Verified results

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **182 passed, 1 warning** (existing ChromaDB deprecation); `data/long_term_memory.json` contains no ABC/test entries.
- `cd frontend && npm run build`: succeeded with zero TypeScript/build errors.
- Live API smoke: `GET /api/health` returned `{"status":"ok","symbols_count":29,"vector_count":1769}`; `POST /api/chat` for "What is the current gold price and signal?" returned status `partial`, sources `["live_market:GC=F:2026-12-18"]`, tools `live_market_signal` and `external_market_lookup`, 2 model calls, ~15.95s latency. Server shut down cleanly.

### Launch commands (two terminals)

- Terminal 1 (API): `PYTHONPATH=src .venv/bin/python -m uvicorn api:app --host 0.0.0.0 --port 8000`
- Terminal 2 (Frontend): `cd frontend && npm run dev` (open `http://localhost:3000`)

## 2026-12-18 — requirements.txt snapshot
Exported exact installed `.venv` versions to `requirements.txt` (minus the editable self-reference); no environment or source changes.

## 2026-12-18 — Pre-demo hardening, full verification, and one-command launcher

### Changes

- Hardened `src/pakfin/providers/live_market.py` with per-call daemon-thread deadlines (history 10s, FX 5s, metadata 3s) so yfinance hangs raise `TimeoutError` and fall back to `data/cache/*.json` without blocking the API.
- Hardened `api.py`: clean JSON errors for resource-load failure (503), workflow timeout (504), and unexpected exceptions; CORS confirmed for `http://localhost:3000` and `http://127.0.0.1:3000`.
- Added minimal thread follow-up context resolution in `src/pakfin/research/graph.py` plus deterministic missing-fundamental/forecast disclosure for anti-hallucination, and surfaced support/resistance in `src/pakfin/ui/views.py`. Updated interpreter/synthesis prompts in `streamlit_app.py`.
- Created executable `start_pakfin.sh` (stale-port cleanup, API health wait, production Next.js start with build check, `Ctrl+C` cleanup of both process groups).

### Verification

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **182 passed, 1 warning in 7.46s**; `data/long_term_memory.json` has zero ABC/test entries.
- `cd frontend && npm run build`: succeeded with zero TypeScript/build errors.
- Launcher smoke: API health `ok`, frontend HTTP 200, banner printed, `Ctrl+C` stopped both servers cleanly and freed ports 8000/3000.
- Live demo queries on one thread_id:
  1. Gold price/support/resistance/signal — **pass** (23.13s, `live_market_signal`, `external_market_lookup`; latest close 3653.0, support 3425.2, resistance 4157.7002, bearish SELL BIAS).
  2. HBL January 2024 performance — **pass** (8.59s, `historical_price_lookup`; Jan 1 115.75 → Jan 31 111.18 PKR).
  3. “Based on that…” risk-range follow-up — **pass** (7.75s, `historical_price_lookup`; resolved HBL January 2024 from thread memory; fresh-thread reset correctly asked for clarification).
  4. HBL Q3 2025 net profit + next-month price — **pass** anti-hallucination (12.94s, `historical_price_lookup`, `financial_document_search`; explicitly stated net profit unavailable and no future price prediction; status `partial`).

## 2026-12-18 — Cheapest verified OpenAI model evaluation

### Model availability (direct `create_chat_model()` calls)

- `gpt-5-nano`: **unavailable** — OpenAI `404` “model has been deprecated”.
- `gpt-4.1-nano`: **unavailable** — OpenAI `404` “model has been deprecated”.
- `gpt-6-luna`: **available** (returned `OK`; usage captured: 11 input / 4 output tokens).
- Decision: keep `PAKFIN_CHAT_MODEL=gpt-6-luna` in `.env`; `.env.example` already matched. No model switch was made.

### Real PakFin graph run on `gpt-6-luna` (pricing $0.10 input / $0.50 output per 1M)

| Query | Result | Latency | Input / output tokens | Estimated cost |
|---|---|---:|---:|---:|
| 1. Gold price/support/resistance/signal | PASS (`partial`, grounded live source) | 25.522s | 6,417 / 2,205 | $0.001744 |
| 2. HBL January 2024 | PASS (`complete`, historical prices/trend) | 7.648s | 18,282 / 2,136 | $0.002896 |
| 3. “Based on that…” risk range (same thread) | PASS (`complete`, short-term memory resolved HBL Jan 2024) | 8.060s | 18,801 / 2,343 | $0.003052 |
| 4. HBL Q3 2025 net profit + next-month price | PASS anti-hallucination (`partial`; net profit unavailable, no forecast) | 9.764s | 47,985 / 2,712 | $0.006155 |

- Total observed for the 4-query demo: **$0.013847**; zero graph/tool/LLM errors, structured outputs and routing passed.
- Projected `gpt-5-nano` cost for the same token counts: **$0.008333** total (~40% lower), but the model is unavailable on this account.
- Verification: `PYTHONPATH=src .venv/bin/python -m pytest -q` — **182 passed, 1 warning in 4.96s**; `data/long_term_memory.json` has zero ABC/test entries.

## 2026-12-18 — Collapsed-sidebar header and greeting/off-topic intent handling

### Changes

- `frontend/src/app/page.tsx`: when the sidebar is collapsed, the header now shows an Open sidebar button, gradient PakFin icon + wordmark, and a compact `+` New Chat button wired to the existing new-chat handler.
- `src/pakfin/research/graph.py`: added deterministic `conversation_intent()` / `is_conversation_question()` classifier (`greeting` full-match and off-topic keyword patterns), a `conversation` node and router branch before financial interpretation, with zero tools/model calls. Greetings return warm `complete` replies; off-topic requests return polite `unavailable` financial-focus replies.
- `api.py` and `src/pakfin/ui/views.py`: guard long-term-memory writes so greeting/off-topic turns are never saved.
- Cleaned stale greeting entries from `data/long_term_memory.json`; added `tests/unit/test_conversation_intents.py` covering both intents, zero findings/sources, trace routing, and preservation of genuine financial questions.

### Verification

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **187 passed, 1 warning in 13.12s**.
- `cd frontend && npm run build`: succeeded with zero TypeScript/build errors.
- Fresh API smoke on port 8010: both test questions returned `tools: []`, `sources: []`, `model_calls: 0`; memory findings count stayed 25 → 25; `data/long_term_memory.json` contains no greeting/ABC/recipe entries.

## 2026-12-19 — Warm off-topic refusals, disclaimer deduplication, and saved-history loading

### Changes

- `src/pakfin/research/graph.py`: expanded deterministic off-topic/greeting routing with typo-tolerant matching and random-entity detection before interpretation; off-topic replies now return one short warm paragraph and greetings are briefer; removed duplicated advice disclaimer limitation.
- `src/pakfin/ui/views.py`: deduplicated repeated summary/unavailable/limitation text in `_natural_answer` and passed saved-finding transcript metadata to memory.
- `src/pakfin/memory.py`, `api.py`: persisted rendered response, sources, tool names, model calls, latency, thread ID, and finding ID in saved findings; normalized `GET /api/memory` entries and added `GET /api/memory/findings/{finding_id}`.
- `frontend/src/app/page.tsx`: wired Saved Findings clicks to restore query/response/sources/trace/thread context, with loading and empty-transcript notices; preserved thread/session state across item switches and `+ New Chat`.
- `tests/unit/test_conversation_intents.py`, `tests/unit/test_memory_history.py`: added tests for typo/random-entity refusals, single-paragraph reply, disclaimer deduplication, and saved-history metadata routes.

### Verification

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **192 passed, 1 warning in 3.30s**.
- `cd frontend && npm run build`: succeeded with zero TypeScript/build errors.
- Exact reply for `"i wnat vesit mareey please give me the trap plan"`: `I can't assist with this, as it falls outside the scope of PakFin—I'm here to help with PSX stocks, live gold prices, and market research.`
