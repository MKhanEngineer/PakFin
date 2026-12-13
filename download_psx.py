"""Optional command-line PSX refresh utility.

Importing this module never contacts a provider or writes a file. Refreshed data
is written to a unique staging path and must be reviewed before use.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Sequence

import pandas as pd

from pakfin.data.csv_loader import DatasetReadError, load_historical_dataset

logger = logging.getLogger(__name__)

# Top PSX stocks (add more if you like)
SYMBOLS = ["OGDC","HBL","LUCK","ENGRO","PPL","MCB","UBL","FFC","HUBC","MARI",
           "PSO","EFERT","MEBL","SYS","TRG","NBP","DGKC","MLCF","FCCL","POL",
           "BAHL","BAFL","MTL","NESTLE","ILP","KAPCO","PAEL","SNGP","SSGC","CHCC"]

def from_psx(sym, start, end):
    from psx import stocks            # uses PSX /historical route
    df = stocks(sym, start=start, end=end)
    return df.reset_index() if df is not None and not df.empty else None

def from_yahoo(sym, start, end):
    import yfinance as yf
    df = yf.download(f"{sym}.KA", start=start, end=end,
                     auto_adjust=False, progress=False)
    if df.empty:
        return None
    df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    return df.reset_index()

PRICE_COLUMNS = ("Date", "Open", "High", "Low", "Close", "Volume", "Symbol")
DataSource = Callable[[str, date, date], pd.DataFrame | None]
PROTECTED_NAMES = {"psx_5year_data.csv", "psx_5year_data_original_backup.csv"}


@dataclass(frozen=True)
class DownloadResult:
    data: pd.DataFrame
    failed_symbols: tuple[str, ...]
    source_counts: dict[str, int]


def download_dataset(
    *,
    symbols: Sequence[str],
    start: date,
    end: date,
    sources: Sequence[tuple[str, DataSource]] | None = None,
) -> DownloadResult:
    """Fetch rows through caller-selected sources; provider calls are injectable."""
    if start > end:
        raise ValueError("start date must not be after end date")
    selected_sources = sources or (("psx", from_psx), ("yahoo", from_yahoo))
    frames: list[pd.DataFrame] = []
    failed: list[str] = []
    source_counts = {name: 0 for name, _ in selected_sources}

    for raw_symbol in symbols:
        symbol = raw_symbol.strip().upper()
        if not symbol:
            failed.append(raw_symbol)
            continue
        for name, fetch in selected_sources:
            try:
                frame = fetch(symbol, start, end)
            except Exception as exc:  # one unavailable source must not halt refresh
                logger.warning("Refresh source %s failed for %s: %s", name, symbol, exc)
                continue
            if frame is None or frame.empty:
                continue
            frame = frame.reset_index() if "Date" not in frame.columns else frame.copy()
            if "Date" not in frame.columns:
                frame = frame.rename(columns={frame.columns[0]: "Date"})
            frame["Symbol"] = symbol
            if not set(PRICE_COLUMNS).issubset(frame.columns):
                logger.warning("Refresh source %s returned incomplete columns for %s", name, symbol)
                continue
            frames.append(frame.loc[:, PRICE_COLUMNS].copy())
            source_counts[name] += 1
            break
        else:
            failed.append(symbol)

    data = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=PRICE_COLUMNS)
    return DownloadResult(data=data, failed_symbols=tuple(failed), source_counts=source_counts)


def write_staged_download(
    data: pd.DataFrame,
    *,
    output_dir: str | Path = "data/refresh",
    now: datetime | None = None,
) -> Path:
    """Write and validate a unique staged CSV without touching canonical inputs."""
    root = Path(__file__).resolve().parent
    output_root = Path(output_dir)
    if not output_root.is_absolute():
        output_root = root / output_root
    output_root.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    target = output_root / f"psx_5year_data_{stamp.strftime('%Y%m%dT%H%M%S%fZ')}.csv"

    protected = {(root / "data" / name).resolve() for name in PROTECTED_NAMES}
    if target.resolve() in protected:
        raise ValueError("Refusing to write to a protected PSX source file")
    if not set(PRICE_COLUMNS).issubset(data.columns):
        raise ValueError("staged data is missing required PSX columns")

    # Exclusive creation prevents same-timestamp refreshes from overwriting data.
    with target.open("x", encoding="utf-8", newline="") as stream:
        data.loc[:, PRICE_COLUMNS].to_csv(stream, index=False)
    try:
        validated = load_historical_dataset(target)
        if validated.issues or not validated.observations:
            raise ValueError(
                f"staged refresh failed validation: {len(validated.issues)} issue(s), "
                f"{len(validated.observations)} valid row(s)"
            )
    except (DatasetReadError, ValueError):
        target.unlink(missing_ok=True)
        raise
    return target


def main() -> None:
    end = date.today()
    result = download_dataset(
        symbols=SYMBOLS,
        start=end - timedelta(days=5 * 365),
        end=end,
    )
    output = write_staged_download(result.data)
    print("Staged:", output, result.data.shape, "| sources:", result.source_counts)
    print("Failed:", list(result.failed_symbols))


if __name__ == "__main__":
    main()
