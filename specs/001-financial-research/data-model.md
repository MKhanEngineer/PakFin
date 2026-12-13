# Data Model: PakFin Financial Research Assistant

**Source**: [Feature specification](spec.md) and [implementation plan](plan.md)

## Entities

### Company

Represents a PSX issuer selected by the user or referenced by evidence.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `symbol` | string | yes | Normalize whitespace/case; must match an observed or externally validated symbol before querying |
| `name` | string | no | Preserve source spelling and source reference |
| `exchange` | string | no | Use PSX when confirmed by source |

**Relationships**: Has many historical observations, external market results, financial documents, and findings.

### Historical Market Observation

One structured local OHLCV row. The source CSV remains the system of record and is never modified by reads.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `symbol` | string | yes | Non-empty; normalized join key |
| `observation_date` | date | yes | Parseable source date; retain source representation if parsing fails |
| `open` | decimal/numeric | yes | Finite and non-negative; source value preserved for audit |
| `high` | decimal/numeric | yes | Finite, non-negative; must be at least open/close/low when source semantics support this check |
| `low` | decimal/numeric | yes | Finite, non-negative; must not exceed open/close/high when source semantics support this check |
| `close` | decimal/numeric | yes | Finite and non-negative |
| `volume` | integer/numeric | yes | Finite and non-negative for the inspected source; source semantics retained |
| `source_id` | string | yes | Identifies protected file and row/date/symbol context |
| `retrieved_at` | timezone-aware datetime | yes | File acquisition time if known; if unknown, represent as unknown rather than invent it |
| `source_period` | date range | yes | Coverage range of the source file/version; not proof of a record on every date |

**Relationships**: Belongs to one Company. Referenced by structured query results and calculated findings.

**Integrity**: Flag duplicate `(symbol, observation_date)` keys and conflicting values. Never fill a missing row with zero or interpolation. Distinguish absent calendar dates from missing expected trading sessions unless a reliable PSX calendar exists.

### Financial Document

An original source document and its immutable identity/metadata.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `document_id` | string | yes | Stable ID derived from source identity/content version |
| `title` | string | yes | Non-empty source title or explicitly marked filename fallback |
| `issuer_or_subject` | string | no | Link to Company when verified |
| `document_type` | string | no | Annual report, interim report, notice, or other source label |
| `publication_date` | date | no | Parsed only when supported by document metadata/content |
| `source_uri` | string | yes | Local path or provider URL; no fabricated URL |
| `content_hash` | string | yes | Identifies the ingested source version |
| `language` | string | no | Detected/declared language with confidence or unknown |

**Relationships**: Has many Document Chunks and may support many Findings.

### Document Chunk

A citeable retrieval unit associated with the original document.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `chunk_id` | string | yes | Unique within index; stable for the same document version and location |
| `document_id` | string | yes | Must reference an ingested Financial Document |
| `text` | string | yes | Non-empty extracted source text; do not replace with an LLM summary |
| `page_number` | integer | no | Positive when source has pages |
| `section_path` | string | no | Original heading hierarchy when available |
| `chunk_index` | integer | yes | Non-negative source order |
| `issuer_or_subject` | string | no | Filterable metadata, copied from verified document metadata |
| `publication_date` | date | no | Copied from verified document metadata |

**Relationships**: Belongs to one Financial Document; may be cited by many Findings.

### External Market Result

A validated fact returned by a configured provider.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `provider_id` | string | yes | Configured provider identifier |
| `symbol` | string | yes | Must match requested or provider-validated identity |
| `metric` | string | yes | Provider field mapped to an explicit canonical field and unit |
| `value` | decimal/numeric/string | yes | Type and domain validated; invalid values rejected |
| `currency_or_unit` | string | no | Required where interpretation depends on unit/currency |
| `observation_time` | timezone-aware datetime/date | yes | Describes when the market fact applies, not when retrieved |
| `retrieved_at` | timezone-aware datetime | yes | Recorded at retrieval in UTC |
| `source_uri_or_reference` | string | yes | Inspectable provider/source reference where available |
| `status` | enum | yes | `validated`, `stale`, `invalid`, or `unavailable` |

**Relationships**: May relate to one Company and support Findings. A failed/invalid result is not treated as a market observation.

### Research Request

A normalized user request for a question, price lookup, comparison, or report.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `request_id` | string | yes | Unique per request |
| `question` | string | yes | Non-empty; retain only as long as needed for the active session in MVP |
| `intent` | enum | yes | `research`, `historical_prices`, `comparison`, or `report`; if uncertain, ask or use explicit unsupported response |
| `symbols` | list[string] | no | Resolve to known symbols; ask on ambiguity |
| `date_range` | start/end dates | no | Start <= end; absent dates must be explicit in result coverage |
| `metrics` | list[string] | no | Each maps to a documented supported definition |
| `include_live_data` | boolean | no | True only when current information is requested or local information is insufficient and an optional provider is configured |
| `requested_at` | timezone-aware datetime | yes | UTC internal timestamp |

### Research Finding

A validated item of evidence or a deterministic calculation used by a response.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `finding_id` | string | yes | Unique within request |
| `kind` | enum | yes | `fact`, `calculation`, `analysis`, `assumption`, or `unavailable` |
| `claim` | string | yes | Human-readable; quantitative factual claims require evidence/calculation links |
| `value` | numeric/string | no | Preserve units and precision separately |
| `unit` | string | no | Explicit when relevant |
| `period` | date range/string | no | Relevant period/observation date |
| `source_ids` | list[string] | yes | Every fact must reference source IDs; empty only for `unavailable` or disclosed `assumption` |
| `calculation_definition` | string | no | Required for calculated values |
| `evidence_status` | enum | yes | `verified`, `conflicting`, `incomplete`, or `unavailable` |

**Relationships**: Belongs to one Research Request; references one or more historical observations, document chunks, or external results.

### Source Reference

A validated, inspectable source used by a Research Finding or Research Answer.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `source_id` | string | yes | Stable identifier matching a returned, validated evidence item |
| `source_type` | enum | yes | `historical_market`, `financial_document`, or `external_market` |
| `title_or_name` | string | yes | Source name/title or an explicit filename fallback |
| `source_uri_or_reference` | string | yes | Real local path/row reference or provider reference; never fabricate a URL |
| `observation_time` | timezone-aware datetime/date | no | When a market fact applies, when known |
| `publication_date` | date | no | Document publication date, when supported |
| `retrieved_at` | timezone-aware datetime | no | UTC retrieval time when known; unknown remains absent |
| `page_number` | integer | no | Positive when the source has page numbers |
| `section_path` | string | no | Most precise source section/location available |

**Integrity**: Answer-level source references contain only sources that passed evidence validation. Conflicting, incomplete, invalid, or unavailable source attempts are described in findings/limitations and cannot support factual claims.

### Coverage

Describes the period and completeness of evidence relevant to a Research Answer.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `requested_period` | date range | no | Inclusive requested range, when applicable |
| `returned_period` | date range | no | Actual earliest/latest evidence period; not proof of continuous coverage |
| `unobserved_calendar_dates` | list[date] | yes | Dates with no local observation, when applicable; do not label as missed trading sessions without a reliable calendar |
| `notes` | list[string] | yes | Source coverage and gaps, without implying unsupported availability |

### Research Report / Answer

The user-visible response built from Findings.

| Field | Type | Required | Validation |
|---|---|---:|---|
| `request_id` | string | yes | Must match the active request |
| `status` | enum | yes | `complete`, `partial`, `needs_clarification`, or `unavailable` |
| `summary` | string | yes | May contain no unsupported quantitative claim |
| `findings` | list[Research Finding] | yes | Each rendered citation resolves to a finding/source |
| `source_references` | list[Source Reference] | yes | Contains only validated evidence and includes identity plus relevant date/time/location when known |
| `coverage` | Coverage | yes | Periods/gaps when relevant; empty periods must not imply continuous coverage |
| `unavailable_items` | list[string] | yes | Explicitly lists missing information relevant to the question |
| `limitations` | list[string] | yes | Conflicts, stale/unavailable sources, assumptions, and other evidence limits |
| `generated_at` | timezone-aware datetime | yes | UTC internally; localized for display |
| `data_classification` | enum | yes | `historical`, `live`, or `mixed` with each value separately labeled |

**Relationships**: Answers one Research Request and includes its Findings, validated Source References, Coverage, unavailable items, and limitations.

**Integrity**: Every factual finding must resolve to one or more `source_references` in this answer. Only an explicitly disclosed assumption or unavailable finding may have no source IDs. Quantitative claims must match a validated observation or deterministic calculation and its stated inputs/period. Any citation ID absent from the validated source set invalidates the answer for display.

## Key State Transitions

- External result: `requested → received → validated | invalid | unavailable`; only validated results can support factual answers.
- Document ingestion: `discovered → parsed → metadata_validated → indexed`; parse or metadata failures are retained as errors and not indexed as complete evidence.
- Request: `received → interpreted → sources_queried → evidence_validated → answered | partially_answered | unavailable`; unsupported claims are omitted and limitations remain visible.
