# Quickstart: PakFin Foundation

This guide covers the project foundation. Feature scenarios below become runnable only
after their corresponding implementation tasks are complete.

## Prerequisites

- Python 3.14 and a clean virtual environment.
- No model provider, financial-data provider, or credentials are needed for foundation tests.
- Existing PSX CSVs remain read-only and are not loaded or written by foundation tests.

## Install and Validate the Foundation

From the repository root:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env  # Optional local configuration; keep .env private.
python -m pytest -q tests/unit
```

Foundation validation confirms that the package and settings import, environment overrides
are validated, credentials are represented safely and redacted from logs, and pytest
discovers tests under `tests/`.

## Planned MVP Validation Scenarios

These scenarios require the related feature tasks to be implemented first.

1. **Local historical lookup**: Query a known symbol and dates observed in the source CSV. Confirm exact matching OHLCV rows, historical labels, date coverage, and source reference.
2. **Missing coverage**: Query outside the local date range with no external provider configured. Confirm an unavailable message and latest local observation date; confirm no fabricated row appears.
3. **Structured comparison**: Compare two symbols with overlapping source dates. Confirm the shared period, stated metric definition, deterministic output, table/chart labels, and visible gaps.
4. **Document retrieval**: Add a small test financial report fixture, index it into a temporary Chroma location, query a fact, and confirm cited document title/page/section and publication date. Remove the fixture and confirm the empty-corpus response.
5. **External provider path**: Use a fake provider response for valid, stale, malformed, rate-limited, timeout, and unavailable cases. Confirm provider identity/retrieval time and graceful fallback to valid local observations.
6. **Answer provenance**: Ask a question requiring multiple sources. Confirm every displayed fact maps to a validated finding/source ID, calculations include their basis, and historical/live values are separately labeled.
7. **Dataset preservation**: Hash both protected CSVs before and after UI queries, document indexing, unit tests, and integration tests. Hashes must remain identical. Perform any refresh test only against a temporary copy and verify output is staged separately.
8. **Credential safety**: Run a provider/model integration using a test secret and verify it appears in neither displayed output nor captured application logs.

## Planned Full Test Commands

```bash
pytest -q tests/unit
pytest -q tests/integration
pytest -q
```

## Expected Outcome

All unit and integration checks pass; local historical queries use structured source records; document answers cite source locations; no-provider and failure cases clearly report unavailable information; and both protected PSX CSV hashes remain unchanged.

See [data-model.md](data-model.md) and the [research request/answer contract](contracts/research-request-answer.md) for the response model, and the [external data provider contract](contracts/financial-data-provider.md) for provider behavior.
