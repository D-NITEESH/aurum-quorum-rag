"""Ingest annual-report PDFs into Qdrant (dense) and JSON BM25 corpus."""

import json
import logging
import uuid
from pathlib import Path

import psycopg2
import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

from src.config import Settings, get_settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


class ChunkRecord(BaseModel):
    """Single document chunk with source and page metadata."""

    chunk_id: str
    text: str
    source_id: str
    ticker: str
    page: int


def extract_pdf_chunks(
    docs_dir: Path, chunk_size: int = 800, chunk_overlap: int = 150
) -> tuple[list[ChunkRecord], list[str]]:
    """Parse PDFs in docs_dir with PyMuPDF and split into tiktoken chunks."""
    pdf_paths = sorted(docs_dir.glob("*.pdf"))
    if not pdf_paths:
        raise FileNotFoundError(f"No PDF files found in {docs_dir}")

    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    chunks: list[ChunkRecord] = []
    tickers: list[str] = []

    for pdf_path in pdf_paths:
        ticker = pdf_path.stem.split("_")[0].upper()
        tickers.append(ticker)
        doc = pymupdf.open(pdf_path)
        if doc.is_encrypted:
            raise ValueError(f"PDF is encrypted and cannot be read: {pdf_path}")

        page_texts = 0
        for page_idx, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if not text:
                continue
            page_texts += 1
            for split_idx, piece in enumerate(splitter.split_text(text)):
                chunk_id = str(
                    uuid.uuid5(
                        uuid.NAMESPACE_DNS,
                        f"{pdf_path.name}:{page_idx}:{split_idx}",
                    )
                )
                chunks.append(
                    ChunkRecord(
                        chunk_id=chunk_id,
                        text=piece,
                        source_id=pdf_path.name,
                        ticker=ticker,
                        page=page_idx,
                    )
                )
        if page_texts == 0:
            raise ValueError(f"No extractable text found (possibly scanned): {pdf_path}")

    return chunks, sorted(set(tickers))


def ingest_pdfs(
    docs_dir: Path, qdrant_url: str, bm25_path: Path, settings: Settings
) -> dict:
    """Chunk PDFs, embed with settings.embedding_model, upsert Qdrant, save JSON BM25 corpus."""
    chunks, tickers = extract_pdf_chunks(
        docs_dir=docs_dir,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )

    logger.info("Extracted %d chunks from %d PDFs (%s)", len(chunks), len(tickers), tickers)

    bm25_path.parent.mkdir(parents=True, exist_ok=True)
    bm25_path.write_text(
        json.dumps([c.model_dump() for c in chunks], indent=2),
        encoding="utf-8",
    )

    model = SentenceTransformer(settings.embedding_model)
    vectors = model.encode(
        [c.text for c in chunks],
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    client = QdrantClient(url=qdrant_url, timeout=60)
    vector_dim = int(vectors.shape[1])
    if client.collection_exists(settings.qdrant_collection):
        client.delete_collection(settings.qdrant_collection)
    client.create_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=VectorParams(size=vector_dim, distance=Distance.COSINE),
    )

    batch_size = 100
    for start in range(0, len(chunks), batch_size):
        end = start + batch_size
        points = [
            PointStruct(
                id=chunk.chunk_id,
                vector=vectors[idx].tolist(),
                payload=chunk.model_dump(),
            )
            for idx, chunk in enumerate(chunks[start:end], start=start)
        ]
        client.upsert(collection_name=settings.qdrant_collection, points=points)

    logger.info(
        "Upserted %d chunks into Qdrant collection '%s' and saved BM25 corpus to %s",
        len(chunks),
        settings.qdrant_collection,
        bm25_path,
    )
    return {
        "pdf_count": len(tickers),
        "pdf_tickers": tickers,
        "chunk_count": len(chunks),
    }


def write_ingestion_summary(pdf_summary: dict, settings: Settings) -> Path:
    """Query PostgreSQL counts and write evals/results/ingestion.json."""
    with psycopg2.connect(settings.postgres_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM financial_metrics;")
        sql_row_count = int(cur.fetchone()[0])
        cur.execute("SELECT DISTINCT ticker FROM financial_metrics ORDER BY ticker;")
        sql_tickers = [row[0] for row in cur.fetchall()]

    result = {
        **pdf_summary,
        "sql_row_count": sql_row_count,
        "sql_tickers": sql_tickers,
    }
    out_path = Path("evals/results/ingestion.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    cfg = get_settings()
    summary = ingest_pdfs(
        docs_dir=Path("data/documents"),
        qdrant_url=cfg.qdrant_url,
        bm25_path=cfg.bm25_corpus_path,
        settings=cfg,
    )
    out = write_ingestion_summary(summary, cfg)
    print(f"Wrote ingestion summary to {out}")
