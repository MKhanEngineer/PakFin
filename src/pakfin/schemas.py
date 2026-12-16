"""Validated data models shared by the PakFin data layer."""

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum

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


class ResearchIntent(StrEnum):
    """Supported interpretation categories for a research request."""

    RESEARCH = "research"
    HISTORICAL_PRICES = "historical_prices"
    COMPARISON = "comparison"
    REPORT = "report"


class FindingKind(StrEnum):
    """Evidence and interpretation categories used in a research answer."""

    FACT = "fact"
    CALCULATION = "calculation"
    ANALYSIS = "analysis"
    ASSUMPTION = "assumption"
    UNAVAILABLE = "unavailable"


class EvidenceStatus(StrEnum):
    """Validation state for a candidate research finding."""

    VERIFIED = "verified"
    CONFLICTING = "conflicting"
    INCOMPLETE = "incomplete"
    UNAVAILABLE = "unavailable"


class ResearchAnswerStatus(StrEnum):
    """Completion state of a user-facing research response."""

    COMPLETE = "complete"
    PARTIAL = "partial"
    NEEDS_CLARIFICATION = "needs_clarification"
    UNAVAILABLE = "unavailable"


class DataClassification(StrEnum):
    """Market-data freshness categories in a research answer."""

    HISTORICAL = "historical"
    LIVE = "live"
    MIXED = "mixed"


class SourceType(StrEnum):
    """Canonical source categories that may support findings."""

    HISTORICAL_MARKET = "historical_market"
    FINANCIAL_DOCUMENT = "financial_document"
    EXTERNAL_MARKET = "external_market"


def _normalize_required_text(value: object, field_name: str) -> object:
    if isinstance(value, str):
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{field_name} must not be empty")
        return normalized
    return value


def _normalize_optional_text(value: object) -> object:
    if isinstance(value, str):
        normalized = value.strip()
        return normalized or None
    return value


def _as_utc(value: datetime, field_name: str) -> datetime:
    if value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value.astimezone(timezone.utc)


class ResearchRequest(BaseModel):
    """Original user question plus any resolved research parameters."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    request_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    intent: ResearchIntent
    symbols: list[str] = Field(default_factory=list)
    date_range: DateRange | None = None
    metrics: list[str] = Field(default_factory=list)
    include_live_data: bool = False
    requested_at: datetime

    @field_validator("request_id", "question", mode="before")
    @classmethod
    def validate_required_text(cls, value: object, info) -> object:
        return _normalize_required_text(value, info.field_name)

    @field_validator("symbols", mode="before")
    @classmethod
    def normalize_symbols(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            normalized: list[object] = []
            for symbol in value:
                if not isinstance(symbol, str) or not symbol.strip():
                    raise ValueError("symbols must contain non-empty strings")
                normalized.append(symbol.strip().upper())
            return normalized
        return value

    @field_validator("metrics", mode="before")
    @classmethod
    def normalize_metrics(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            normalized: list[object] = []
            for metric in value:
                if not isinstance(metric, str) or not metric.strip():
                    raise ValueError("metrics must contain non-empty strings")
                normalized.append(metric.strip())
            return normalized
        return value

    @field_validator("requested_at")
    @classmethod
    def normalize_requested_at(cls, value: datetime) -> datetime:
        return _as_utc(value, "requested_at")


class ResearchFinding(BaseModel):
    """A validated fact, deterministic calculation, analysis, or limitation."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    finding_id: str = Field(min_length=1)
    kind: FindingKind
    claim: str = Field(min_length=1)
    value: Decimal | str | None = None
    unit: str | None = None
    period: DateRange | date | str | None = None
    source_ids: list[str]
    calculation_definition: str | None = None
    evidence_status: EvidenceStatus

    @field_validator("finding_id", "claim", mode="before")
    @classmethod
    def validate_required_text(cls, value: object, info) -> object:
        return _normalize_required_text(value, info.field_name)

    @field_validator("source_ids", mode="before")
    @classmethod
    def validate_source_ids(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            normalized: list[object] = []
            for source_id in value:
                if not isinstance(source_id, str) or not source_id.strip():
                    raise ValueError("source_ids must contain non-empty strings")
                normalized.append(source_id.strip())
            return normalized
        return value

    @field_validator("unit", "calculation_definition", mode="before")
    @classmethod
    def normalize_optional_text_fields(cls, value: object) -> object:
        return _normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_evidence_requirements(self) -> "ResearchFinding":
        if self.kind is FindingKind.CALCULATION and not self.calculation_definition:
            raise ValueError("calculation findings require a calculation_definition")
        return self


class SourceReference(BaseModel):
    """Inspectable identity and provenance for a validated evidence source."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    source_id: str = Field(min_length=1)
    source_type: SourceType
    title_or_name: str = Field(min_length=1)
    source_uri_or_reference: str = Field(min_length=1)
    observation_time: datetime | date | None = None
    publication_date: date | None = None
    retrieved_at: datetime | None = None
    page_number: int | None = Field(default=None, gt=0)
    section_path: str | None = None

    @field_validator("source_id", "title_or_name", "source_uri_or_reference", mode="before")
    @classmethod
    def validate_required_source_text(cls, value: object, info) -> object:
        return _normalize_required_text(value, info.field_name)

    @field_validator("section_path", mode="before")
    @classmethod
    def normalize_section_path(cls, value: object) -> object:
        return _normalize_optional_text(value)

    @field_validator("observation_time", mode="before")
    @classmethod
    def parse_date_only_observation_time(cls, value: object) -> object:
        # JSON mode represents a `date` as YYYY-MM-DD. Parse that form as a
        # date before Pydantic can coerce it to a naive midnight datetime.
        if isinstance(value, str) and len(value) == 10:
            try:
                return date.fromisoformat(value)
            except ValueError:
                return value
        return value

    @field_validator("observation_time")
    @classmethod
    def normalize_observation_time(
        cls, value: datetime | date | None
    ) -> datetime | date | None:
        if isinstance(value, datetime):
            return _as_utc(value, "observation_time")
        return value

    @field_validator("retrieved_at")
    @classmethod
    def normalize_retrieved_at(cls, value: datetime | None) -> datetime | None:
        if value is not None:
            return _as_utc(value, "retrieved_at")
        return None


class Coverage(BaseModel):
    """Requested/returned periods and explicit known historical gaps."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    requested_period: DateRange | None = None
    returned_period: DateRange | None = None
    unobserved_calendar_dates: list[date]
    notes: list[str]

    @field_validator("notes", mode="before")
    @classmethod
    def validate_notes(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            return [
                note.strip() if isinstance(note, str) else note
                for note in value
            ]
        return value


class ResearchAnswer(BaseModel):
    """Canonical structured answer returned by the US2 research workflow."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    request_id: str = Field(min_length=1)
    status: ResearchAnswerStatus
    summary: str = Field(min_length=1)
    findings: list[ResearchFinding]
    source_references: list[SourceReference]
    coverage: Coverage
    unavailable_items: list[str]
    limitations: list[str]
    generated_at: datetime
    data_classification: DataClassification

    @field_validator("request_id", "summary", mode="before")
    @classmethod
    def validate_required_answer_text(cls, value: object, info) -> object:
        return _normalize_required_text(value, info.field_name)

    @field_validator("generated_at")
    @classmethod
    def normalize_generated_at(cls, value: datetime) -> datetime:
        return _as_utc(value, "generated_at")

    @field_validator("unavailable_items", "limitations", mode="before")
    @classmethod
    def normalize_disclosures(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            return [
                item.strip() if isinstance(item, str) else item
                for item in value
            ]
        return value
