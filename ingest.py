"""
ingest.py - Build monthly PSX stock summaries and store them in Chroma DB.

Reads the configured PSX CSV, summarizes each (Symbol, Month) group,
and embeds those monthly summaries using sentence-transformers/all-MiniLM-L6-v2.
"""

from pathlib import Path

import pandas as pd
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from pakfin.config import get_settings

COLLECTION_NAME = "psx_monthly_summaries"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def build_monthly_documents(csv_path: Path | None = None) -> tuple[list[Document], list[str]]:
    """Load daily PSX data and return one summary Document per (Symbol, Month)."""
    settings = get_settings()
    if csv_path is None:
        csv_path = settings.psx_data_path
    df = pd.read_csv(csv_path)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values(["Symbol", "Date"]).reset_index(drop=True)
    df["Month"] = df["Date"].dt.to_period("M").astype(str)

    documents: list[Document] = []
    ids: list[str] = []

    for (symbol, month), group in df.groupby(["Symbol", "Month"], sort=True):
        open_price = float(group["Open"].iloc[0])
        close_price = float(group["Close"].iloc[-1])
        high_price = float(group["High"].max())
        low_price = float(group["Low"].min())
        avg_volume = float(group["Volume"].mean())

        pct_change = ((close_price - open_price) / open_price * 100.0) if open_price else 0.0
        if pct_change > 0:
            trend = "up"
        elif pct_change < 0:
            trend = "down"
        else:
            trend = "flat"

        text = (
            f"Stock {symbol} in {month}: "
            f"Open {open_price:.2f}, Close {close_price:.2f}, "
            f"High {high_price:.2f}, Low {low_price:.2f}, "
            f"Average Volume {avg_volume:,.0f}, "
            f"Change {pct_change:+.2f}%, Trend {trend}."
        )

        documents.append(
            Document(
                page_content=text,
                metadata={
                    "symbol": str(symbol),
                    "month": str(month),
                    "trend": trend,
                    "pct_change": round(pct_change, 2),
                },
            )
        )
        ids.append(f"{symbol}_{month}")

    return documents, ids


def main() -> None:
    settings = get_settings()
    data_path = Path(settings.psx_data_path)
    chroma_dir = Path(settings.vector_store_dir)

    print(f"Loading data from {data_path}...")
    documents, ids = build_monthly_documents(data_path)
    print(f"Built {len(documents)} monthly summaries.")

    print(f"Loading embedding model {EMBEDDING_MODEL}...")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)

    chroma_dir.mkdir(parents=True, exist_ok=True)
    print(f"Storing embeddings in {chroma_dir}...")
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(chroma_dir),
    )

    # Upsert in batches so re-running ingest.py updates instead of duplicating
    batch_size = 200
    for i in range(0, len(documents), batch_size):
        vectorstore.add_documents(
            documents=documents[i : i + batch_size],
            ids=ids[i : i + batch_size],
        )

    print(f"Done! Stored {vectorstore._collection.count()} monthly summaries in {chroma_dir}.")


if __name__ == "__main__":
    main()
