"""Free yfinance-based live market fetcher with local JSON cache fallback."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

import pandas as pd
import yfinance as yf
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class OHLCVRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class LiveMarketQuote(BaseModel):
    model_config = ConfigDict(extra="ignore")

    symbol: str
    ticker: str
    currency: str | None = None
    source: str
    as_of: str | None = None
    latest_close: float | None = None
    previous_close: float | None = None
    daily_change_pct: float | None = None
    history: list[OHLCVRow] = Field(default_factory=list)
    pkr_per_usd: float | None = None
    latest_close_pkr_approx: float | None = None
    error: str | None = None


GOLD_ALIASES = {"GOLD", "XAU", "XAUUSD", "GC=F"}
GLOBAL_TICKERS = {
    "AAPL",
    "MSFT",
    "GOOGL",
    "GOOG",
    "AMZN",
    "META",
    "NVDA",
    "TSLA",
    "JPM",
    "V",
    "MA",
    "BRK-B",
}
DEFAULT_PERIOD = "6mo"
HISTORY_TIMEOUT_S = 10.0
METADATA_TIMEOUT_S = 3.0
FX_TIMEOUT_S = 5.0


def _run_with_timeout(func: Callable[[], T], timeout_s: float) -> T:
    """Run a blocking provider call in a daemon thread with a hard deadline."""
    outcome: dict[str, Any] = {}

    def target() -> None:
        try:
            outcome["value"] = func()
        except BaseException as exc:  # preserve provider exceptions for fallback handling
            outcome["error"] = exc

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(timeout_s)
    if worker.is_alive():
        raise TimeoutError(f"provider call timed out after {timeout_s:.1f}s")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


def _cache_dir() -> Path:
    return Path("data/cache")


def _safe_symbol(symbol: str) -> str:
    return "".join(ch for ch in symbol.upper() if ch.isalnum() or ch in ("-", "_", "=")).strip() or "UNKNOWN"


def _cache_path(symbol: str) -> Path:
    return _cache_dir() / f"{_safe_symbol(symbol)}.json"


def resolve_ticker(symbol: str) -> tuple[str, str]:
    raw = (symbol or "").strip()
    upper = raw.upper()
    if upper in GOLD_ALIASES:
        return "GOLD", "GC=F"
    if "." in upper or "=" in upper or "^" in upper or upper in GLOBAL_TICKERS:
        return upper, upper
    # Heuristic: common PSX symbols are short alpha codes.
    if upper.isalpha() and 2 <= len(upper) <= 6:
        return upper, f"{upper}.KA"
    return upper, upper


def _rows_from_history(df: pd.DataFrame) -> list[OHLCVRow]:
    rows: list[OHLCVRow] = []
    if df is None or df.empty:
        return rows
    frame = df.copy()
    frame = frame.reset_index()
    date_col = "Date" if "Date" in frame.columns else frame.columns[0]
    for _, row in frame.iterrows():
        try:
            dt = pd.to_datetime(row[date_col])
            if pd.isna(dt):
                continue
            close = row.get("Close")
            if pd.isna(close):
                continue
            rows.append(
                OHLCVRow(
                    date=dt.date().isoformat(),
                    open=float(row.get("Open", close)),
                    high=float(row.get("High", close)),
                    low=float(row.get("Low", close)),
                    close=float(close),
                    volume=None if pd.isna(row.get("Volume")) else float(row.get("Volume")),
                )
            )
        except Exception:
            continue
    return rows


def _fetch_pkr_per_usd() -> float | None:
    try:
        df = _run_with_timeout(
            lambda: yf.Ticker("PKR=X").history(period="5d", interval="1d", auto_adjust=False),
            FX_TIMEOUT_S,
        )
        rows = _rows_from_history(df)
        if rows:
            return rows[-1].close
    except Exception:
        return None
    return None


def _write_cache(symbol: str, payload: dict[str, Any]) -> None:
    path = _cache_path(symbol)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_cache(symbol: str) -> dict[str, Any] | None:
    path = _cache_path(symbol)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def fetch_live_market(symbol: str, *, period: str = DEFAULT_PERIOD, force_refresh: bool = False) -> LiveMarketQuote:
    """Fetch recent market history using yfinance with cache fallback.

    Supports gold aliases (GC=F), PSX symbols (<SYMBOL>.KA heuristic), and explicit global tickers.
    """
    normalized, ticker = resolve_ticker(symbol)
    cache_key = normalized or ticker
    now = datetime.now(timezone.utc).isoformat()

    if not force_refresh:
        # no-op here; we still try live first, cache only on failure
        pass

    try:
        df = _run_with_timeout(
            lambda: yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False),
            HISTORY_TIMEOUT_S,
        )
        history = _rows_from_history(df)
        if not history:
            raise RuntimeError(f"No market history returned for {ticker}")

        latest = history[-1]
        prev = history[-2] if len(history) > 1 else None
        daily_change_pct = None
        if prev and prev.close:
            daily_change_pct = ((latest.close - prev.close) / prev.close) * 100.0

        currency = None
        try:
            def _currency_from_metadata() -> str | None:
                fast = getattr(yf.Ticker(ticker), "fast_info", None)
                if fast is None:
                    return None
                return getattr(fast, "currency", None) or (fast.get("currency") if isinstance(fast, dict) else None)

            currency = _run_with_timeout(_currency_from_metadata, METADATA_TIMEOUT_S)
        except Exception:
            currency = None

        pkr_per_usd = _fetch_pkr_per_usd() if normalized == "GOLD" else None
        latest_close_pkr_approx = (latest.close * pkr_per_usd) if (pkr_per_usd and latest.close) else None

        quote = LiveMarketQuote(
            symbol=normalized,
            ticker=ticker,
            currency=currency,
            source="yfinance_live",
            as_of=latest.date,
            latest_close=latest.close,
            previous_close=prev.close if prev else None,
            daily_change_pct=round(daily_change_pct, 4) if daily_change_pct is not None else None,
            history=history,
            pkr_per_usd=pkr_per_usd,
            latest_close_pkr_approx=round(latest_close_pkr_approx, 4) if latest_close_pkr_approx else None,
            error=None,
        )
        payload = quote.model_dump(mode="json")
        payload["cached_at"] = now
        _write_cache(cache_key, payload)
        _write_cache(ticker, payload)
        return quote
    except Exception as exc:
        cached = _read_cache(cache_key) or _read_cache(ticker)
        if cached:
            cached["source"] = "cache_fallback"
            cached["error"] = f"Live fetch failed; using cache: {type(exc).__name__}"
            try:
                return LiveMarketQuote.model_validate(cached)
            except Exception:
                pass
        return LiveMarketQuote(
            symbol=normalized,
            ticker=ticker,
            currency=None,
            source="unavailable",
            as_of=None,
            latest_close=None,
            previous_close=None,
            daily_change_pct=None,
            history=[],
            error=f"Live fetch failed and no cache available: {type(exc).__name__}: {exc}",
        )
