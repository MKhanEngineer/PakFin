from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from pakfin.providers.financial_data import (
    ExternalDataUnavailable,
    ExternalMarketRequest,
    ExternalMarketResult,
    ExternalMarketStatus,
    TransientProviderError,
)
from pakfin.tools import external_data
from pakfin.tools.external_data import fetch_external_data


REQUESTED_AT = datetime(2025, 2, 3, 9, 0, tzinfo=timezone.utc)
OBSERVED_AT = datetime(2025, 2, 3, 8, 30, tzinfo=timezone.utc)
RETRIEVED_AT = datetime(2025, 2, 3, 9, 1, tzinfo=timezone.utc)


def request(**overrides: object) -> ExternalMarketRequest:
    values: dict[str, object] = {
        "request_id": "request-1",
        "symbol": " abc ",
        "fields": ["close"],
        "period": "current",
        "requested_at": REQUESTED_AT,
    }
    values.update(overrides)
    return ExternalMarketRequest.model_validate(values)


def result(**overrides: object) -> ExternalMarketResult:
    values: dict[str, object] = {
        "provider_id": "sample-provider",
        "symbol": "ABC",
        "metric": "close",
        "value": "12.3400",
        "currency_or_unit": "PKR/share",
        "observation_time": OBSERVED_AT,
        "retrieved_at": RETRIEVED_AT,
        "source_uri_or_reference": "fixture:ABC:close",
        "status": ExternalMarketStatus.VALIDATED,
    }
    values.update(overrides)
    return ExternalMarketResult.model_validate(values)


class FakeProvider:
    provider_id = "sample-provider"

    def __init__(self, responses: list[object]) -> None:
        self.responses = list(responses)
        self.calls = 0

    def fetch(self, request: ExternalMarketRequest) -> ExternalMarketResult:
        self.calls += 1
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


def test_request_normalizes_symbol_and_requires_aware_request_timestamp() -> None:
    parsed = request()

    assert parsed.symbol == "ABC"
    assert parsed.fields == ("close",)
    assert parsed.period == "current"
    with pytest.raises(ValidationError):
        request(requested_at=datetime(2025, 2, 3, 9, 0))


@pytest.mark.parametrize("status", list(ExternalMarketStatus))
def test_result_accepts_each_contract_status(status: ExternalMarketStatus) -> None:
    assert result(status=status).status is status


def test_result_validates_value_and_required_source_identity() -> None:
    parsed = result(value="12.3400")

    assert parsed.value == Decimal("12.3400")
    assert parsed.provider_id == "sample-provider"
    assert parsed.source_uri_or_reference == "fixture:ABC:close"
    with pytest.raises(ValidationError):
        result(value="NaN")
    with pytest.raises(ValidationError):
        result(source_uri_or_reference=" ")


def test_result_preserves_observation_and_retrieval_times_as_utc() -> None:
    parsed = result(
        observation_time=datetime(2025, 2, 3, 13, 30, tzinfo=timezone.utc),
        retrieved_at=datetime(2025, 2, 3, 14, 1, tzinfo=timezone.utc),
    )

    assert parsed.observation_time == datetime(2025, 2, 3, 13, 30, tzinfo=timezone.utc)
    assert parsed.retrieved_at == datetime(2025, 2, 3, 14, 1, tzinfo=timezone.utc)
    assert result(observation_time=date(2025, 2, 3)).observation_time == date(2025, 2, 3)
    with pytest.raises(ValidationError):
        result(observation_time=datetime(2025, 2, 3, 8, 30))
    with pytest.raises(ValidationError):
        result(retrieved_at=datetime(2025, 2, 3, 9, 1))


@pytest.mark.parametrize(
    "status",
    [ExternalMarketStatus.STALE, ExternalMarketStatus.INVALID, ExternalMarketStatus.UNAVAILABLE],
)
def test_nonvalidated_provider_statuses_are_returned_without_retry(
    status: ExternalMarketStatus,
) -> None:
    provider = FakeProvider([result(status=status)])

    response = fetch_external_data(request(), provider)

    assert response.status is status
    assert provider.calls == 1


def test_validated_result_keeps_provider_identity_and_both_timestamps() -> None:
    supplied = result()
    provider = FakeProvider([supplied])

    response = fetch_external_data(request(), provider)

    assert response is supplied
    assert response.provider_id == "sample-provider"
    assert response.source_uri_or_reference == "fixture:ABC:close"
    assert response.observation_time == OBSERVED_AT
    assert response.retrieved_at == RETRIEVED_AT
    assert provider.calls == 1


def test_no_provider_returns_explicit_unavailable_without_a_market_value() -> None:
    response = fetch_external_data(request(), None)

    assert isinstance(response, ExternalDataUnavailable)
    assert response.status is ExternalMarketStatus.UNAVAILABLE
    assert response.attempts == 0
    assert response.request_id == "request-1"
    assert "not configured" in response.safe_message


def test_transient_failures_retry_within_the_attempt_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    delays: list[float] = []
    monkeypatch.setattr(external_data.time, "sleep", delays.append)
    provider = FakeProvider(
        [
            TransientProviderError(retry_after_seconds=0.25),
            TransientProviderError(retry_after_seconds=60),
            result(),
        ]
    )

    response = fetch_external_data(request(), provider)

    assert response.status is ExternalMarketStatus.VALIDATED
    assert provider.calls == 3
    assert delays == [0.25, external_data.MAX_RETRY_DELAY_SECONDS]


def test_exhausted_transient_failures_return_unavailable() -> None:
    provider = FakeProvider(
        [TransientProviderError(), TransientProviderError(), TransientProviderError()]
    )

    response = fetch_external_data(request(), provider)

    assert isinstance(response, ExternalDataUnavailable)
    assert response.attempts == external_data.MAX_ATTEMPTS
    assert provider.calls == external_data.MAX_ATTEMPTS


def test_invalid_identity_or_unrequested_metric_is_not_validated() -> None:
    mismatch = FakeProvider([result(symbol="XYZ")])
    unexpected_metric = FakeProvider([result(metric="volume")])

    assert fetch_external_data(request(), mismatch).status is ExternalMarketStatus.INVALID
    assert fetch_external_data(request(), unexpected_metric).status is ExternalMarketStatus.INVALID


@pytest.mark.parametrize("attempts", [0, external_data.MAX_ATTEMPTS + 1])
def test_retry_attempt_limit_cannot_be_disabled_or_increased(attempts: int) -> None:
    with pytest.raises(ValueError, match="max_attempts"):
        fetch_external_data(request(), FakeProvider([result()]), max_attempts=attempts)


def test_unexpected_provider_errors_return_safe_unavailable_message() -> None:
    provider = FakeProvider([RuntimeError("provider secret token")])

    response = fetch_external_data(request(), provider)

    assert isinstance(response, ExternalDataUnavailable)
    assert "provider secret token" not in response.safe_message
    assert response.attempts == 1
