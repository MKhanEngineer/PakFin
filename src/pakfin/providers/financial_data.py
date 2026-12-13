"""Provider-neutral request, result, and adapter contract for financial data."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from pakfin.schemas import DateRange


class ExternalMarketStatus(StrEnum):
    """Validation state of an external market result."""

    VALIDATED = "validated"
    STALE = "stale"
    INVALID = "invalid"
    UNAVAILABLE = "unavailable"


class ExternalMarketRequest(BaseModel):
    """A request for explicit market fields from an optional provider."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    request_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    fields: tuple[str, ...] = Field(min_length=1)
    period: DateRange | Literal["current"]
    requested_at: datetime

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("fields", mode="before")
    @classmethod
    def validate_fields(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            fields = tuple(item.strip() for item in value if isinstance(item, str))
            if len(fields) != len(value) or not all(fields):
                raise ValueError("fields must contain non-empty strings")
            if len(set(fields)) != len(fields):
                raise ValueError("fields must not contain duplicates")
            return fields
        return value

    @field_validator("requested_at")
    @classmethod
    def normalize_requested_at(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("requested_at must be timezone-aware")
        return value.astimezone(timezone.utc)


class ExternalMarketResult(BaseModel):
    """One provider-supplied market fact with its source and timestamps."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    provider_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    metric: str = Field(min_length=1)
    value: Decimal | str
    currency_or_unit: str | None = None
    observation_time: date | datetime
    retrieved_at: datetime
    source_uri_or_reference: str = Field(min_length=1)
    status: ExternalMarketStatus

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("value", mode="before")
    @classmethod
    def validate_value(cls, value: object) -> Decimal | str:
        if isinstance(value, bool) or value is None:
            raise ValueError("value must be a finite number or non-empty string")
        if isinstance(value, str):
            normalized = value.strip()
            if not normalized:
                raise ValueError("value must not be empty")
            try:
                number = Decimal(normalized)
            except InvalidOperation:
                return normalized
            if not number.is_finite():
                raise ValueError("numeric value must be finite")
            return number
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("value must be a finite number or non-empty string") from exc
        if not number.is_finite():
            raise ValueError("numeric value must be finite")
        return number

    @field_validator("observation_time")
    @classmethod
    def normalize_observation_time(cls, value: date | datetime) -> date | datetime:
        if isinstance(value, datetime):
            if value.utcoffset() is None:
                raise ValueError("observation_time must be timezone-aware when a datetime")
            return value.astimezone(timezone.utc)
        return value

    @field_validator("retrieved_at")
    @classmethod
    def normalize_retrieved_at(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("retrieved_at must be timezone-aware")
        return value.astimezone(timezone.utc)

    @field_validator("currency_or_unit", mode="before")
    @classmethod
    def normalize_optional_unit(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip()
            return normalized or None
        return value


class ExternalDataUnavailable(BaseModel):
    """Explicit absence of a provider result, with no fabricated market value."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    request_id: str = Field(min_length=1)
    status: Literal[ExternalMarketStatus.UNAVAILABLE] = ExternalMarketStatus.UNAVAILABLE
    safe_message: str = Field(min_length=1)
    attempts: int = Field(ge=0)


class TransientProviderError(Exception):
    """A provider failure that may be retried within the configured bound."""

    def __init__(self, message: str = "transient provider failure", *, retry_after_seconds: float = 0) -> None:
        super().__init__(message)
        self.retry_after_seconds = max(0.0, float(retry_after_seconds))


class FinancialDataProvider(Protocol):
    """Synchronous, provider-neutral adapter contract."""

    @property
    def provider_id(self) -> str:
        """Stable provider identity used in returned provenance."""

    def fetch(self, request: ExternalMarketRequest) -> ExternalMarketResult:
        """Fetch one requested metric and return its validated source metadata."""
