"""Chroma-backed document retriever for monthly PSX summaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from pakfin.config import Settings, get_settings


class ChromaDocumentRetriever:
    """Search monthly PSX summary documents stored in ChromaDB."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        collection_name: str = "psx_monthly_summaries",
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        k: int = 6,
    ) -> None:
        self.settings = settings or get_settings()
        self.collection_name = collection_name
        self.embedding_model = embedding_model
        self.k = k
        self._vectorstore: Chroma | None = None

    def _get_vectorstore(self) -> Chroma:
        if self._vectorstore is None:
            persist_dir = Path(self.settings.vector_store_dir)
            if not persist_dir.exists():
                raise RuntimeError(
                    f"Vector store not found at {persist_dir}. Run ingest.py first."
                )
            embeddings = HuggingFaceEmbeddings(model_name=self.embedding_model)
            self._vectorstore = Chroma(
                collection_name=self.collection_name,
                embedding_function=embeddings,
                persist_directory=str(persist_dir),
            )
        return self._vectorstore

    def count(self) -> int:
        """Return the number of indexed chunks in the Chroma collection."""
        try:
            store = self._get_vectorstore()
            collection = getattr(store, "_collection", None)
            if collection is None:
                return 0
            return int(collection.count())
        except Exception:
            return 0

    def search(
        self,
        *,
        question: str,
        symbols: list[str] | None = None,
        date_range: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Return matching monthly summary chunks with metadata.

        Interface matches research_tools._record_as_dict expectations:
        returns a sequence of dict-like records containing text/metadata.
        """
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")

        store = self._get_vectorstore()
        where: dict[str, Any] | None = None
        normalized_symbols = [s.strip().upper() for s in (symbols or []) if s and s.strip()]
        if len(normalized_symbols) == 1:
            where = {"symbol": normalized_symbols[0]}
        elif len(normalized_symbols) > 1:
            where = {"symbol": {"$in": normalized_symbols}}

        start = end = None
        if isinstance(date_range, dict):
            start = str(date_range.get("start") or "")[:7] or None
            end = str(date_range.get("end") or "")[:7] or None

        def _matches(meta: dict[str, Any]) -> bool:
            symbol = str(meta.get("symbol") or "").upper()
            month = str(meta.get("month") or "")
            if normalized_symbols and symbol not in normalized_symbols:
                return False
            if start and month and month < start:
                return False
            if end and month and month > end:
                return False
            return True

        records: list[dict[str, Any]] = []
        seen: set[str] = set()

        def _add(doc_content: str, meta: dict[str, Any]) -> None:
            symbol = str(meta.get("symbol") or "").upper()
            month = str(meta.get("month") or "")
            chunk_id = f"psx_monthly:{symbol}:{month}" if symbol and month else f"psx_monthly:{len(records)}"
            if chunk_id in seen or not _matches(meta):
                return
            seen.add(chunk_id)
            title = f"PSX monthly summary {symbol} {month}".strip()
            records.append(
                {
                    "source_id": chunk_id,
                    "chunk_id": chunk_id,
                    "document_id": f"psx_monthly_{symbol}" if symbol else "psx_monthly",
                    "title": title,
                    "title_or_name": title,
                    "text": doc_content,
                    "source_uri_or_reference": f"data/psx_5year_data.csv#{symbol}:{month}",
                    "symbol": symbol,
                    "month": month,
                    "trend": meta.get("trend"),
                    "pct_change": meta.get("pct_change"),
                }
            )

        # Semantic search first.
        fetch_k = max(self.k * 8, 30) if (date_range or normalized_symbols) else self.k
        try:
            results = store.similarity_search(question.strip(), k=fetch_k, filter=where)
        except Exception:
            results = []
        for doc in results:
            _add(doc.page_content, dict(doc.metadata or {}))
            if len(records) >= self.k:
                return records

        # Deterministic fallback for symbol/date filters when semantic ranking misses.
        if len(records) < self.k and (normalized_symbols or (start and end)):
            try:
                raw = store.get(where=where, include=["documents", "metadatas"])
            except Exception:
                raw = {}
            docs = raw.get("documents") or []
            metas = raw.get("metadatas") or []
            for content, meta in zip(docs, metas):
                _add(content or "", dict(meta or {}))
                if len(records) >= self.k:
                    break

        # Final fallback: unfiltered semantic search then post-filter.
        if not records and where is not None:
            try:
                results = store.similarity_search(question.strip(), k=max(self.k * 10, 40))
            except Exception:
                results = []
            for doc in results:
                _add(doc.page_content, dict(doc.metadata or {}))
                if len(records) >= self.k:
                    break

        return records[: self.k]
