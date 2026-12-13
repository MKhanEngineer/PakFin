"""
ingest.py - Step 1: Build monthly PSX stock summaries and store them in Chroma DB.

Reads data/psx_5year_data.csv, summarizes each (Symbol, Month) group,
and embeds ONLY those monthly summaries using all-MiniLM-L6-v2 into ./chroma_db.
"""

from pathlib import Path
import pandas as pd
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

DATA_PATH = Path("data/psx_5year_data.csv")
CHROMA_DIR = Path("./chroma_db")
COLLECTION_NAME = "psx_monthly_summaries"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def build_monthly_documents(csv_path: Path = DATA_PATH) -> tuple[list[Document], list[str]]:
    """Load daily PSX data and return one summary Document per (Symbol, Month)."""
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
    print(f"Loading data from {DATA_PATH}...")
    documents, ids = build_monthly_documents(DATA_PATH)
    print(f"Built {len(documents)} monthly summaries.")

    print(f"Loading embedding model {EMBEDDING_MODEL}...")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)

    print(f"Storing embeddings in {CHROMA_DIR}...")
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )

    # Upsert in batches so re-running ingest.py updates instead of duplicating
    batch_size = 200
    for i in range(0, len(documents), batch_size):
        vectorstore.add_documents(
            documents=documents[i : i + batch_size],
            ids=ids[i : i + batch_size],
        )

    print(f"Done! Stored {vectorstore._collection.count()} monthly summaries in {CHROMA_DIR}.")


if __name__ == "__main__":
    main()
