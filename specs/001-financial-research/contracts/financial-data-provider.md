# External Financial Data Provider Contract

This provider-independent boundary supports optional external market/fundamental data. The MVP has no selected or configured production provider; without one, the workflow returns an explicit unavailable result and continues with valid local information.

## Request

- `request_id`: correlation identifier.
- `symbol`: resolved PSX symbol.
- `fields`: explicitly named data fields required by the request.
- `period`: date range or current/live request.
- `requested_at`: timezone-aware UTC timestamp.

## Normalized Response

- `provider_id` and `provider_name`.
- `symbol` and provider-resolved instrument identity.
- `observations`: values mapped to canonical field names, with unit/currency and the time each value describes.
- `retrieved_at`: timezone-aware UTC timestamp set by the client at retrieval.
- `source_reference`: provider URL/reference or documented endpoint/source identity.
- `status`: `validated`, `stale`, `invalid`, or `unavailable`.
- `error_code`/`safe_message`: optional typed failure information without secret values or sensitive provider payloads.

## Provider Adapter Responsibilities

- Read credentials only from environment variables or an approved secret manager.
- Apply finite connection/read timeouts and bounded retries for transient failures; respect provider rate-limit responses and retry instructions.
- Validate symbol identity, field schema, numeric values, units/currency, observation period, freshness, and source timestamps before returning `validated` data.
- Preserve raw provider provenance needed for auditing without logging credentials or exposing sensitive payloads.
- Do not silently map adjusted and unadjusted prices, currencies, or different market sessions into the same field.
- Return typed `stale`, `invalid`, or `unavailable` results rather than raising unhandled provider errors into answer composition.
- Never modify local PSX CSV inputs.

## Selection Gate Before Deployment

A provider may be configured only after its PSX coverage, data definitions, freshness/latency, reliability, licensing/terms, rate limits, and credential process are reviewed. No live-data availability claim is made while the provider is unselected or unconfigured.
