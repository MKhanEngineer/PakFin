"""Deterministic technical signal calculations (no LLM)."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any, Mapping

DISCLAIMER = "Rule-based technical indicator for educational/research use only, not financial advice."


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except Exception:
        return None


def _get(row: Any, *keys: str) -> Any:
    if isinstance(row, Mapping):
        for k in keys:
            if k in row:
                return row[k]
            lk = k.lower()
            for rk, rv in row.items():
                if str(rk).lower() == lk:
                    return rv
        return None
    for k in keys:
        if hasattr(row, k):
            return getattr(row, k)
        lk = k.lower()
        for attr in dir(row):
            if attr.lower() == lk:
                return getattr(row, attr)
    return None


def normalize_ohlcv_rows(rows: list[Any]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for row in rows or []:
        if is_dataclass(row) and not isinstance(row, type):
            row = asdict(row)
        close = _to_float(_get(row, "close", "Close"))
        if close is None:
            continue
        date = _get(row, "date", "Date", "observation_date")
        normalized.append(
            {
                "date": str(date)[:10] if date is not None else None,
                "open": _to_float(_get(row, "open", "Open")) or close,
                "high": _to_float(_get(row, "high", "High")) or close,
                "low": _to_float(_get(row, "low", "Low")) or close,
                "close": close,
                "volume": _to_float(_get(row, "volume", "Volume")),
            }
        )
    # preserve input order; assume chronological ascending if dates exist
    if normalized and all(r["date"] for r in normalized):
        normalized.sort(key=lambda r: r["date"])
    return normalized


def sma(values: list[float], window: int) -> float | None:
    if window <= 0 or len(values) < window:
        return None
    return sum(values[-window:]) / window


def rsi_wilder(closes: list[float], period: int = 14) -> float | None:
    if period <= 0 or len(closes) < period + 1:
        return None
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, period + 1):
        delta = closes[i] - closes[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    for i in range(period + 1, len(closes)):
        delta = closes[i] - closes[i - 1]
        gain = max(delta, 0.0)
        loss = max(-delta, 0.0)
        avg_gain = ((avg_gain * (period - 1)) + gain) / period
        avg_loss = ((avg_loss * (period - 1)) + loss) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def compute_signals(rows: list[Any]) -> dict[str, Any]:
    """Compute deterministic indicators and a rule-based signal from OHLCV rows."""
    data = normalize_ohlcv_rows(rows)
    closes = [r["close"] for r in data]
    reasons: list[str] = []

    latest_close = closes[-1] if closes else None
    prev_close = closes[-2] if len(closes) >= 2 else None
    daily_change_pct = None
    if latest_close is not None and prev_close:
        daily_change_pct = ((latest_close - prev_close) / prev_close) * 100.0

    sma_20 = sma(closes, 20)
    sma_50 = sma(closes, 50)
    rsi_14 = rsi_wilder(closes, 14)

    window_30 = data[-30:] if data else []
    support_30d = min((r["low"] for r in window_30), default=None)
    resistance_30d = max((r["high"] for r in window_30), default=None)

    # Trend rules
    if latest_close is None:
        trend = "Sideways"
        reasons.append("No closing price data available.")
    elif sma_20 is not None and sma_50 is not None:
        if latest_close > sma_20 > sma_50:
            trend = "Bullish"
            reasons.append(f"Close {latest_close:.2f} > SMA20 {sma_20:.2f} > SMA50 {sma_50:.2f}.")
        elif latest_close < sma_20 < sma_50:
            trend = "Bearish"
            reasons.append(f"Close {latest_close:.2f} < SMA20 {sma_20:.2f} < SMA50 {sma_50:.2f}.")
        else:
            trend = "Sideways"
            reasons.append(
                f"Mixed MA alignment (close {latest_close:.2f}, SMA20 {sma_20:.2f}, SMA50 {sma_50:.2f}); no clear trend."
            )
    elif sma_20 is not None:
        if latest_close > sma_20:
            trend = "Bullish"
            reasons.append(f"Close {latest_close:.2f} > SMA20 {sma_20:.2f} (SMA50 unavailable).")
        elif latest_close < sma_20:
            trend = "Bearish"
            reasons.append(f"Close {latest_close:.2f} < SMA20 {sma_20:.2f} (SMA50 unavailable).")
        else:
            trend = "Sideways"
            reasons.append(f"Close equals SMA20 {sma_20:.2f}; no clear trend (SMA50 unavailable).")
    else:
        trend = "Sideways"
        reasons.append("Insufficient history for SMA20/SMA50; trend set to Sideways.")

    # RSI context
    if rsi_14 is None:
        reasons.append("RSI(14) unavailable (insufficient history).")
    elif rsi_14 >= 70:
        reasons.append(f"RSI(14) {rsi_14:.2f} indicates overbought momentum.")
    elif rsi_14 <= 30:
        reasons.append(f"RSI(14) {rsi_14:.2f} indicates oversold momentum.")
    else:
        reasons.append(f"RSI(14) {rsi_14:.2f} is in neutral range.")

    # Signal rules (deterministic)
    if trend == "Bullish" and rsi_14 is not None and rsi_14 < 70:
        signal = "BUY BIAS"
        reasons.append("Rule: Bullish trend with RSI not overbought (<70) => BUY BIAS.")
    elif trend == "Bearish" and rsi_14 is not None and rsi_14 > 30:
        signal = "SELL BIAS"
        reasons.append("Rule: Bearish trend with RSI not oversold (>30) => SELL BIAS.")
    elif trend == "Bullish" and rsi_14 is not None and rsi_14 >= 70:
        signal = "HOLD / NEUTRAL"
        reasons.append("Rule: Bullish trend but RSI overbought (>=70) => HOLD / NEUTRAL.")
    elif trend == "Bearish" and rsi_14 is not None and rsi_14 <= 30:
        signal = "HOLD / NEUTRAL"
        reasons.append("Rule: Bearish trend but RSI oversold (<=30) => HOLD / NEUTRAL.")
    else:
        signal = "HOLD / NEUTRAL"
        reasons.append("Rule: No bullish/bearish confirmation => HOLD / NEUTRAL.")

    if support_30d is not None and resistance_30d is not None:
        reasons.append(f"30-day range support {support_30d:.2f} / resistance {resistance_30d:.2f}.")

    return {
        "latest_close": round(latest_close, 4) if latest_close is not None else None,
        "previous_close": round(prev_close, 4) if prev_close is not None else None,
        "daily_change_pct": round(daily_change_pct, 4) if daily_change_pct is not None else None,
        "sma_20": round(sma_20, 4) if sma_20 is not None else None,
        "sma_50": round(sma_50, 4) if sma_50 is not None else None,
        "rsi_14": round(rsi_14, 4) if rsi_14 is not None else None,
        "support_30d": round(support_30d, 4) if support_30d is not None else None,
        "resistance_30d": round(resistance_30d, 4) if resistance_30d is not None else None,
        "trend": trend,
        "signal": signal,
        "reasons": reasons,
        "disclaimer": DISCLAIMER,
        "row_count": len(data),
    }
