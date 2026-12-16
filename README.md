# PakFin

PakFin is an early-stage, Pakistan-focused financial research assistant. It combines local Pakistan Stock Exchange (PSX) historical price data with a natural-language research workflow designed to keep claims connected to their sources.

## Project overview

PakFin currently provides a Streamlit interface for historical price searches and financial research questions. Its first data source is a local PSX CSV dataset. A configured OpenAI model can interpret a research question and route it through one explicit LangGraph workflow; the workflow collects available evidence, validates its source references, and returns a structured answer.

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
- Use a LangGraph workflow for interpretation, source selection, tool execution, evidence validation, and answer handoff.
- Define LangChain tools for historical prices, document search, and optional external market data behind explicit boundaries.
- Validate research schemas and source IDs, reject unsupported citations, and label findings and answer limitations.
- Display provider-supplied market values separately from local historical observations, including provider and timestamp metadata when such a provider is supplied.
- Fail safely when model configuration or a research source is unavailable; the local historical-search interface can still start without model credentials.

The application currently supplies an unavailable document retriever. Document-search integration is exercised with fakes in tests, but real document retrieval is not implemented or connected.

## How PakFin works

1. The app loads local PSX history from the configured CSV path.
2. A user can search that data by symbol and dates, or submit a natural-language question.
3. For AI research, the configured chat model returns structured routing information. LangGraph selects the requested source tools and gathers their results.
4. The evidence boundary checks findings against returned source references. The answer formatter renders the supported findings and states unavailable information and limitations.

```text
Streamlit interface
  ├── Historical prices ──> Local PSX CSV ──> Structured price query
  └── Financial research ──> OpenAI via LangChain ──> LangGraph workflow
                                              ├── Historical price tool
                                              ├── Document retriever boundary (unavailable in app)
                                              └── Optional market provider boundary (no provider configured)
                                                        ↓
                                          Evidence checks and answer formatting
```

The model is used to interpret and route requests. The current answer composer reuses validated findings; it is not a general financial-analysis engine.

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
│   ├── tools/                    # Historical, document, and provider research tools
│   ├── ui/                       # Historical-search and research views
│   └── schemas.py                # Validated domain and research models
├── streamlit_app.py              # Application entry point and workflow assembly
├── tests/                        # Unit, integration, and end-to-end tests
├── specs/001-financial-research/ # Specification, plan, contracts, and task list
├── .specify/                     # Spec-Kit project configuration and templates
├── .env.example                  # Safe local configuration template
├── history.md                    # Development history and handover notes
└── pyproject.toml                # Python requirements and pytest configuration
```

Local PSX data files are expected under `data/` and are not included in Git.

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

The last verified full test suite passed **164 tests**. These automated tests include fake model, provider, retriever, and UI boundaries where live services are not configured.

## Current limitations

- Browser-based inspection of the running UI is pending; the last runtime preparation confirmed server startup and an HTTP response, but did not visually inspect the tabs in a browser.
- A real OpenAI API request has not been verified. Model configuration and factory behavior have been checked without sending a request.
- Real financial-document ingestion and retrieval are not implemented. The application uses an unavailable retriever boundary; document workflows are tested with fakes.
- No production external financial-data provider is configured. Provider behavior is represented by a contract and tested with fakes.
- Evidence checks validate source identity and basic provenance, but stronger semantic relevance, freshness, requested-period alignment, and document-completeness checks remain future work.
- Company comparison, charts, and trusted calculation workflows are not implemented.
- Performance targets, user testing, and broader specification success-rate thresholds have not been measured.
- Local PSX coverage depends on the dataset supplied by the user; missing calendar dates are not necessarily missing trading sessions.

PakFin does not provide verified investment recommendations or complete real-time market information. It does not guarantee returns or provide personalized investment instructions.

## Future development plans

The remaining Spec-Kit tasks describe possible next work, subject to scope and source decisions:

- Build deterministic company comparison metrics and a comparison view.
- Implement document ingestion, indexing, retrieval, and source-location display using a suitable financial-document corpus.
- Select and integrate a production financial-data provider if one is approved and suitable.
- Strengthen evidence relevance, freshness, period alignment, completeness, and calculation validation.
- Complete browser-based and usability verification, protected-data integrity checks, and performance evaluation.

These items are planned work and are not current application capabilities.

## Project status

The historical price search and the US2 natural-language research workflow are implemented. The last verified full suite passed **164 tests**. Runtime dependencies are declared in `pyproject.toml`, and OpenAI model settings are documented for local configuration.

Live model behavior, browser-based UI inspection, document retrieval, and a production financial-data provider remain unverified or unimplemented as described above. The project is under active development; see [`history.md`](history.md) for verification notes and [`tasks.md`](specs/001-financial-research/tasks.md) for the current task breakdown.
