# PakFin

PakFin is a Pakistan-focused financial research assistant. It is being developed with Spec-Kit and Spec-Driven Development. The current implementation focuses on reading local PSX historical prices safely, reporting coverage, and keeping optional provider data separate from historical observations.

## Problem and objectives

Historical market data can be incomplete or out of date, while external data may have different dates and sources. PakFin aims to make the source and period of each value clear, preserve missing-data information, and avoid presenting unsupported values as facts.

Current objectives:

- Use the downloaded PSX CSV as the primary source for historical price searches.
- Report actual coverage and unobserved calendar dates without filling gaps.
- Keep provider identity, source reference, observation time, and retrieval time with provider-supplied results.
- Preserve the original PSX datasets and backups.
- Build toward evidence-grounded financial research, company comparisons, and document reports through the specifications in `specs/001-financial-research/`.

## Current features

Implemented and covered by the current test suite:

- Read-only CSV loading, row validation, duplicate/conflict reporting, and structured symbol/date queries.
- Historical search view with local-first lookup, source coverage, historical labels, and visible calendar gaps.
- Separate display of provider-supplied results, including current/live labels and provider/source timestamps.
- Graceful unavailable output when a provider is not configured or fails.
- A provider-neutral result and adapter boundary with status validation and bounded retries. No production financial-data provider is selected.
- PSX refresh utility that writes validated staged files rather than overwriting the protected source files.
- Environment-based settings and credential redaction in application logs.

The task plan currently records the foundation and User Story 1 tasks through T022 as complete. US2 research answers, US3 company comparison, and US4 document research/reporting remain planned and are not implemented.

## Technology

Declared project dependencies in `pyproject.toml`:

- Python 3.14
- pandas
- Pydantic Settings (with Pydantic)
- python-dotenv
- pytest for development and validation

The UI code is written against Streamlit, but Streamlit is not currently declared in `pyproject.toml`. LangChain, LangGraph, Chroma, and a concrete financial-data provider are not part of the current declared application dependencies or implemented workflows.

## Project structure

```text
.
├── src/pakfin/
│   ├── config.py                 # Environment settings
│   ├── logging_config.py         # Logging and secret redaction
│   ├── schemas.py                # Historical market data models
│   ├── data/                     # Read-only CSV loading and queries
│   ├── providers/                # Optional financial-data boundary
│   ├── tools/                    # Provider execution boundary
│   └── ui/                       # Historical-search view
├── streamlit_app.py              # Streamlit entrypoint
├── download_psx.py               # Optional staged data refresh utility
├── tests/                        # Unit, integration, and end-to-end tests
├── specs/001-financial-research/ # Specification, plan, contracts, tasks
├── .specify/                     # Spec-Kit templates and workflows
├── .agents/skills/               # Repository Spec-Kit skills
├── data/                         # Local PSX datasets; ignored by Git
├── history.md                    # Development history and handover
└── pyproject.toml                # Package and test configuration
```

`ingest.py` is a legacy monthly-summary indexing script and is not part of the current structured historical-search flow.

## Installation

PakFin requires Python 3.14. From the project root, create and activate a virtual environment, then install the package and development dependencies:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
```

On Windows PowerShell, activate the environment with:

```powershell
.\.venv\Scripts\Activate.ps1
```

The PSX data files are not included in Git. Provide `data/psx_5year_data.csv` and, where applicable, `data/psx_5year_data_original_backup.csv` locally. These files are protected inputs and application reads do not modify them.

## Environment configuration

Copy the safe example file for local configuration:

```bash
cp .env.example .env
```

`.env` is ignored by Git. Settings use the `PAKFIN_` prefix. The example lists the available names, including:

- `PAKFIN_LOG_LEVEL`
- `PAKFIN_DATA_DIR`, `PAKFIN_PSX_DATA_PATH`, `PAKFIN_PSX_BACKUP_PATH`
- `PAKFIN_FINANCIAL_DOCUMENTS_DIR`, `PAKFIN_VECTOR_STORE_DIR`
- `PAKFIN_CHAT_MODEL`, `PAKFIN_CHAT_MODEL_PROVIDER`, `PAKFIN_EMBEDDING_MODEL`
- `PAKFIN_FINANCIAL_DATA_PROVIDER`
- `PAKFIN_LLM_API_KEY`, `PAKFIN_FINANCIAL_DATA_API_KEY`

No model or financial-data provider is enabled by default. The repository does not include credentials or a concrete provider adapter.

## Running the application

The entrypoint is `streamlit_app.py`. The intended launch command is:

```bash
streamlit run streamlit_app.py
```

Streamlit is not currently declared as a dependency, so a fresh installation using only `.[dev]` does not provide the command. The app has been tested through a Streamlit-compatible test double; launching it in a real Streamlit runtime has not been verified.

## Running tests

Run the full test suite from the project root:

```bash
python -m pytest -q
```

The latest recorded full-suite run passed **70 tests**. Tests use temporary or synthetic data and do not write to the protected source datasets.

## Development status

The repository task list marks T001–T022 complete, including historical lookup, provider boundaries, the search view, and its tests. The next incomplete task is T023, which starts US2 schema tests. US2, US3, and US4 are not implemented; their specifications and task breakdown are planning artifacts, not evidence of completed features.

See [history.md](history.md) for the session-by-session record and [tasks.md](specs/001-financial-research/tasks.md) for task status.

## Known limitations

- There is no selected or configured production financial-data provider. Provider behavior is exercised with fakes.
- Streamlit is not declared in the project dependencies, and the real application runtime has not been launched in this environment.
- Natural-language research answers, document retrieval/reporting, and company comparisons are not implemented.
- Unobserved dates do not prove that PSX was open; no trading calendar is bundled.
- `download_psx.py` requires external source packages for its concrete refresh adapters; those packages are not declared in the project manifest. Use the staged-output protections and review refresh results before use.
- `ingest.py` is a legacy vector-indexing script, not the current market-query path.
