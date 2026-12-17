from __future__ import annotations

import json
from pathlib import Path

import pytest

from pakfin.analysis.signals import compute_signals
from pakfin.providers.live_market import fetch_live_market, resolve_ticker


def _rows(closes: list[float]) -> list[dict[str, object]]:
    rows = []
    day = 1
    month = 1
    for i, close in enumerate(closes, start=1):
        rows.append(
            {
                "date": f"2025-{month:02d}-{day:02d}",
                "open": close * 0.999,
                "high": close * 1.01,
                "low": close * 0.99,
                "close": close,
                "volume": 1000 + i,
            }
        )
        day += 1
        if day > 28:
            day = 1
            month += 1
            if month > 12:
                month = 1
    return rows


def test_resolve_ticker_aliases() -> None:
    assert resolve_ticker("gold")[1] == "GC=F"
    assert resolve_ticker("XAU")[1] == "GC=F"
    assert resolve_ticker("HBL")[1] == "HBL.KA"
    assert resolve_ticker("AAPL")[1] == "AAPL"


def test_signal_bullish_buy_bias() -> None:
    # Uptrend with small pullbacks keeps RSI below overbought threshold.
    closes = []
    price = 100.0
    for i in range(80):
        price += (0.5, 0.1, -0.3, -0.1)[i % 4]
        closes.append(round(price, 2))
    result = compute_signals(_rows(closes))
    assert result["trend"] == "Bullish"
    assert result["signal"] == "BUY BIAS"
    assert result["rsi_14"] is not None and result["rsi_14"] < 70
    assert result["sma_20"] is not None and result["sma_50"] is not None
    assert any("BUY BIAS" in r for r in result["reasons"])


def test_signal_bearish_sell_bias() -> None:
    closes = []
    price = 200.0
    for i in range(80):
        price -= (0.5, 0.1, -0.3, -0.1)[i % 4]
        closes.append(round(price, 2))
    result = compute_signals(_rows(closes))
    assert result["trend"] == "Bearish"
    assert result["signal"] == "SELL BIAS"
    assert result["rsi_14"] is not None and result["rsi_14"] > 30
    assert any("SELL BIAS" in r for r in result["reasons"])


def test_signal_sideways_hold() -> None:
    closes = [100 + ((-1) ** i) * 0.2 for i in range(80)]
    result = compute_signals(_rows(closes))
    assert result["trend"] == "Sideways"
    assert result["signal"] == "HOLD / NEUTRAL"


def test_signal_overbought_bullish_is_hold() -> None:
    # Strong surge to push RSI high while trend remains bullish.
    closes = [100 + i * 0.2 for i in range(60)] + [112 + i * 3 for i in range(20)]
    result = compute_signals(_rows(closes))
    assert result["trend"] == "Bullish"
    assert result["rsi_14"] is not None and result["rsi_14"] >= 70
    assert result["signal"] == "HOLD / NEUTRAL"


def test_cache_fallback_on_fetch_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    cache_dir = tmp_path / "data" / "cache"
    cache_dir.mkdir(parents=True)
    payload = {
        "symbol": "HBL",
        "ticker": "HBL.KA",
        "currency": "PKR",
        "source": "yfinance_live",
        "as_of": "2026-12-16",
        "latest_close": 123.45,
        "previous_close": 120.0,
        "daily_change_pct": 2.875,
        "history": _rows([119, 120, 123.45]),
        "pkr_per_usd": None,
        "latest_close_pkr_approx": None,
        "error": None,
        "cached_at": "2026-12-16T00:00:00+00:00",
    }
    (cache_dir / "HBL.json").write_text(json.dumps(payload), encoding="utf-8")

    class BoomTicker:
        def history(self, *args, **kwargs):
            raise RuntimeError("network down")

    monkeypatch.setattr("pakfin.providers.live_market.yf.Ticker", lambda *a, **k: BoomTicker())

    quote = fetch_live_market("HBL")
    assert quote.source == "cache_fallback"
    assert quote.latest_close == 123.45
    assert quote.ticker == "HBL.KA"
    assert "cache" in (quote.error or "").lower()
