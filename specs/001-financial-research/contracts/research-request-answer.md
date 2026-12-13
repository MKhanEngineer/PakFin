# Research Request and Answer Contract

This contract describes the framework-independent boundary between the Streamlit interface, research workflow, and domain services. It is a logical service contract for the MVP, not a REST API.

## Research Request

Required fields:

- `question`: non-empty user request.
- `request_id`: unique identifier for correlation.
- `requested_at`: timezone-aware timestamp, normalized to UTC internally.

Optional interpreted fields:

- `intent`: `research`, `historical_prices`, `comparison`, or `report`.
- `symbols`: resolved PSX symbols; ambiguous names require clarification.
- `date_range`: inclusive `start`/`end` ISO dates, with `start <= end`.
- `metrics`: explicit supported metric identifiers.
- `include_live_data`: true only when current information is requested or local information is insufficient and a configured provider is available.

The interface submits original natural language. Interpretation may propose fields, but unresolved company/date/metric ambiguity must be surfaced to the user before a definitive comparison.

## Research Answer

The workflow returns a structured answer containing:

- `request_id`: identifier matching the active request.
- `status`: `complete`, `partial`, `needs_clarification`, or `unavailable`.
- `summary`: answer text grounded only in validated findings.
- `findings`: typed facts, calculations, analysis, assumptions, or unavailable items.
- `source_references`: stable source IDs and source identity/path, relevant observation/publication/retrieval time, and page/section when available. Only evidence that passed validation may appear here.
- `coverage`: requested/returned periods and known absent observations or source gaps. Coverage does not imply continuous observations or a missed trading session without a reliable calendar.
- `unavailable_items`: required evidence or information that could not be retrieved or validated.
- `data_classification`: `historical`, `live`, or `mixed`; mixed answers label each data item independently.
- `limitations`: conflicts, stale/unavailable sources, missing calculations, and relevant assumptions.
- `generated_at`: timezone-aware timestamp.

## Invariants

1. Every factual finding references one or more validated `source_references`; only disclosed assumptions and unavailable findings may have no source IDs.
2. Every calculation includes inputs, period, named metric definition, units, and rounding rule.
3. Every live/provider result includes provider identity, observation time, and retrieval time.
4. Historical price queries use structured observations, never document-vector similarity.
5. A citation ID not present in the validated `source_references` invalidates the answer for display.
6. Missing data is returned as absent/unavailable, never synthesized as a numeric observation.
7. Provider or retrieval failures may produce a partial answer if valid local evidence remains.
8. The request/answer objects contain no provider credentials or secret values.
