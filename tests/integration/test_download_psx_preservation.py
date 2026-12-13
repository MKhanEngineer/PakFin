from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path

import pandas as pd

from download_psx import download_dataset, write_staged_download


ROOT = Path(__file__).parents[2]
PROTECTED = (
    ROOT / "data/psx_5year_data.csv",
    ROOT / "data/psx_5year_data_original_backup.csv",
)


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def test_mocked_refresh_writes_only_to_staging_and_preserves_sources(tmp_path: Path) -> None:
    before = {path: digest(path) for path in PROTECTED}

    def fake_source(symbol: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "Open": [10.0],
                "High": [12.0],
                "Low": [9.0],
                "Close": [11.0],
                "Volume": [100],
            },
            index=pd.DatetimeIndex(["2024-01-02"], name="Date"),
        )

    result = download_dataset(
        symbols=["ABC"],
        start=date(2024, 1, 1),
        end=date(2024, 1, 5),
        sources=(("fixture", fake_source),),
    )
    output = write_staged_download(
        result.data,
        output_dir=tmp_path,
        now=datetime(2024, 1, 6, tzinfo=timezone.utc),
    )

    assert output.parent == tmp_path
    assert output.name.startswith("psx_5year_data_")
    assert output.resolve() not in {path.resolve() for path in PROTECTED}
    assert output.exists()
    assert result.failed_symbols == ()
    assert result.source_counts == {"fixture": 1}
    assert {path: digest(path) for path in PROTECTED} == before


def test_refresh_does_not_overwrite_existing_staged_file(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        [{"Date": "2024-01-02", "Open": 10, "High": 12, "Low": 9, "Close": 11, "Volume": 100, "Symbol": "ABC"}]
    )
    now = datetime(2024, 1, 6, tzinfo=timezone.utc)
    output = tmp_path / "psx_5year_data_20240106T000000000000Z.csv"
    output.write_text("preserve-existing-staged-file\n")

    try:
        write_staged_download(frame, output_dir=tmp_path, now=now)
    except FileExistsError:
        pass
    else:
        raise AssertionError("refresh unexpectedly overwrote an existing staged file")

    assert output.read_text() == "preserve-existing-staged-file\n"
