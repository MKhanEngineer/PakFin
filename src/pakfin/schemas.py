"""Validated data models shared by the PakFin data layer."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class DateRange(BaseModel):
    """Inclusive range of dates."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    start: date
    end: date

    @model_validator(mode="after")
    def check_order(self) -> "DateRange":
        if self.start > self.end:
            raise ValueError("start date must not be after end date")
        return self


class Company(BaseModel):
    """Known issuer identity; name and exchange may be absent from local data."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    symbol: str = Field(min_length=1)
    name: str | None = None
    exchange: str | None = None

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("name", "exchange", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class HistoricalMarketObservation(BaseModel):
    """One validated, source-backed OHLCV observation."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    symbol: str = Field(min_length=1)
    observation_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int = Field(ge=0)
    source_id: str = Field(min_length=1)
    # The CSV does not contain its original retrieval time. Keep the required field
    # explicit and nullable instead of making up a timestamp.
    retrieved_at: datetime | None
    source_period: DateRange

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("open", "high", "low", "close", mode="before")
    @classmethod
    def validate_price(cls, value: object) -> Decimal:
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError("price is missing")
        try:
            parsed = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("price must be numeric") from exc
        if not parsed.is_finite():
            raise ValueError("price must be finite")
        if parsed < 0:
            raise ValueError("price must not be negative")
        return parsed

    @field_validator("volume", mode="before")
    @classmethod
    def validate_volume(cls, value: object) -> int:
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError("volume is missing")
        try:
            parsed = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("volume must be numeric") from exc
        if not parsed.is_finite() or parsed < 0:
            raise ValueError("volume must be finite and non-negative")
        if parsed != parsed.to_integral_value():
            raise ValueError("volume must be a whole number")
        return int(parsed)

    @field_validator("retrieved_at")
    @classmethod
    def require_timezone_for_known_timestamp(
        cls, value: datetime | None
    ) -> datetime | None:
        if value is not None and value.utcoffset() is None:
            raise ValueError("retrieved_at must be timezone-aware")
        return value

    @model_validator(mode="after")
    def check_ohlc_consistency(self) -> "HistoricalMarketObservation":
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("high must be at least open, close, and low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("low must be at most open, close, and high")
        return self
