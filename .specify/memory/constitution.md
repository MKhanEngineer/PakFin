<!--
Sync Impact Report
Version change: unversioned scaffold → 1.0.0
Modified principles: scaffold placeholders → I. Financial Accuracy and Traceability;
  II. Evidence Integrity and Data Preservation; III. Pakistan Market Research Methods;
  IV. Modular and Secure Engineering; V. Spec-Driven Quality
Added sections: Technology and Data Constraints; Development Workflow
Removed sections: none
Follow-up TODOs: Confirm the original ratification date.
-->
# PakFin Constitution

## Core Principles

### I. Financial Accuracy and Traceability
PakFin MUST present financial information accurately, with clear source references and
the relevant publication, retrieval, or observation timestamp. It MUST distinguish sourced
facts from estimates, assumptions, and analysis. If evidence is unavailable or conflicting,
the system MUST disclose the limitation rather than imply certainty. Every answer containing
market or financial claims MUST make its supporting sources inspectable.

### II. Evidence Integrity and Data Preservation
PakFin MUST NOT fabricate financial data, citations, documents, or source details. It MUST
preserve provenance and freshness metadata through ingestion, retrieval, calculations, and
answer generation. Existing downloaded PSX datasets, especially
`data/psx_5year_data.csv` and `data/psx_5year_data_original_backup.csv`, MUST NOT be deleted
or overwritten by application workflows; updates MUST use separate versioned or otherwise
non-destructive outputs.

### III. Pakistan Market Research Methods
PakFin MUST implement retrieval-augmented generation (RAG) for research over financial
documents, returning supporting references with retrieved claims. Structured financial data
MUST be queried through explicit schemas or structured queries, and numerical calculations
MUST be performed with Python or an appropriate deterministic computation tool, not inferred
by an LLM. When local information is missing or stale, the system MUST use an appropriate
external API where available and record the provider and retrieval time. It MUST identify
when external information cannot be obtained.

### IV. Modular and Secure Engineering
Python MUST be the primary implementation language. LangChain MUST be used for LLM
integration, retrieval, and tool interfaces; LangGraph MUST be used to define agent
workflows. Components MUST have clear responsibilities and maintainable interfaces. API
credentials MUST be supplied through environment variables or an approved secret manager;
credentials MUST NOT be committed to source control or exposed in logs, prompts, or outputs.

### V. Spec-Driven Quality
Changes MUST be developed incrementally through Spec-Driven Development: define or update
the specification, plan, tasks, implementation, and validation artifacts appropriate to the
change. Python modules and financial behavior MUST have unit tests; integrations between
data sources, retrieval, tools, and workflows MUST have integration tests. Tests MUST cover
source attribution, timestamp handling, data preservation, and numerical correctness where
applicable. A change MUST NOT be considered complete until its applicable tests pass and
its specification remains consistent with the implementation.

## Technology and Data Constraints

- Python is the primary language for application and data processing code.
- LangChain provides LLM integration, retrieval, and tool abstractions; LangGraph provides
  agent workflow orchestration.
- Financial document research uses RAG. Market data and calculations use structured data
  access and deterministic Python computation.
- External APIs may supplement local datasets when local coverage is missing or outdated;
  responses retain provider/source identity and retrieval timestamps.
- The downloaded files `data/psx_5year_data.csv` and
  `data/psx_5year_data_original_backup.csv`, as well as other existing downloaded PSX
  datasets, are preserved. Ingestion and refresh processes write to separate outputs and
  require an explicit, reviewed migration to replace any canonical dataset.
- Secrets are read from environment variables or an approved secret manager, never embedded
  in code or checked-in configuration.

## Development Workflow

- Work proceeds in small, reviewable increments, with Spec-Kit artifacts updated before
  implementation when a change alters behavior or requirements.
- Unit tests cover isolated modules and calculation rules. Integration tests cover
  boundaries such as APIs, document ingestion, retrieval, and agent tools. Tests use
  controlled fixtures and MUST NOT mutate preserved PSX datasets.
- Reviews verify factual provenance, timestamp visibility, deterministic calculations,
  secret handling, dataset preservation, modularity, and applicable tests.
- Any exception to a MUST requirement requires an explicit specification amendment that
  records its scope, rationale, and safeguards.

## Governance

This constitution governs product specifications, plans, tasks, implementation, and review.
Amendments MUST be made through the Spec-Kit constitution workflow and MUST update this
document's version and last-amended date. A governance change that adds a principle or
materially expands requirements increments the MINOR version; a backward-incompatible
removal or redefinition increments MAJOR; editorial clarification increments PATCH. All
version components are non-negative integers and follow `MAJOR.MINOR.PATCH`.

Every specification, plan, implementation, and review MUST assess compliance with the
applicable principles. Reviews MUST identify and resolve violations or record an approved
constitution amendment before the affected change is accepted. Tests and review evidence
must demonstrate compliance for data integrity, financial calculations, source traceability,
security, and other applicable requirements. When another project practice conflicts with
this constitution, this constitution takes precedence until amended.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): confirm original adoption date | **Last Amended**: 2026-12-11
