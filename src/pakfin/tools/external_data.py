"""Safe execution of the optional external financial-data boundary."""

from __future__ import annotations

import time

from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
    FinancialDataProvider,
    TransientProviderError,
)

MAX_ATTEMPTS = 3
MAX_RETRY_DELAY_SECONDS = 30.0


def fetch_external_data(
    request: ExternalMarketRequest,
    provider: FinancialDataProvider | None,
    *,
    max_attempts: int = MAX_ATTEMPTS,
) -> ExternalMarketResult | ExternalDataUnavailable:
    """Fetch a requested result, retrying only transient failures a bounded number of times.

    Concrete adapters are responsible for finite connection/read timeouts and for
    mapping raw provider responses to the typed result. No-provider and failed
    outcomes contain no fabricated market value or provider payload.
    """

    if not 1 <= max_attempts <= MAX_ATTEMPTS:
        raise ValueError(f"max_attempts must be between 1 and {MAX_ATTEMPTS}")

    if provider is None:
        return ExternalDataUnavailable(
            request_id=request.request_id,
            safe_message="External financial-data provider is not configured.",
            attempts=0,
        )

    for attempt in range(1, max_attempts + 1):
        try:
            result = provider.fetch(request)
        except TransientProviderError as exc:
            if attempt == max_attempts:
                return _unavailable(request, attempt, "External provider is unavailable.")
            delay = min(exc.retry_after_seconds, MAX_RETRY_DELAY_SECONDS)
            if delay:
                time.sleep(delay)
            continue
        except Exception:
            # Do not expose arbitrary provider exception text, which may contain secrets.
            return _unavailable(request, attempt, "External provider request failed.")

        if (
            result.provider_id != provider.provider_id
            or result.symbol != request.symbol
            or result.metric not in request.fields
        ):
            return result.model_copy(update={"status": ExternalMarketStatus.INVALID})
        return result

    # The bounded loop always returns, but keep an explicit safe fallback.
    return _unavailable(request, max_attempts, "External provider is unavailable.")


def _unavailable(
    request: ExternalMarketRequest, attempts: int, safe_message: str
) -> ExternalDataUnavailable:
    return ExternalDataUnavailable(
        request_id=request.request_id,
        safe_message=safe_message,
        attempts=attempts,
    )
