"""Pipeline RAG com PostgreSQL + pgvector isolado por escritório (office_id).

Responsabilidades:
- Chunking de textos jurídicos preservando parágrafos com overlap configurável.
- Indexação vetorial na tabela `document_chunks` (V3__pgvector_rag.sql).
- Busca por similaridade de cosseno filtrada obrigatoriamente por `office_id`.
- Fallback gracioso quando RAG_ENABLED=false, DATABASE_URL ausente ou sem chave de embedding.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

from .embeddings import EmbeddingError, embed_query, embed_texts, resolve_embedding_provider

logger = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 150
DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.45
EMBED_BATCH_SIZE = 32


def is_rag_enabled() -> bool:
    return os.environ.get("RAG_ENABLED", "true").strip().lower() not in ("0", "false", "no", "off")


def _database_url() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def _connect():
    url = _database_url()
    if not url:
        return None
    import psycopg
    from pgvector.psycopg import register_vector

    conn = psycopg.connect(url)
    register_vector(conn)
    return conn


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Divide um texto jurídico em chunks preservando parágrafos quando possível."""
    cleaned = re.sub(r"\r\n?", "\n", (text or "")).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    chunks: list[str] = []
    current = ""

    def flush(buf: str) -> None:
        buf = buf.strip()
        if buf:
            chunks.append(buf)

    for para in paragraphs:
        if len(para) > chunk_size:
            if current:
                flush(current)
                current = ""
            start = 0
            step = max(1, chunk_size - overlap)
            while start < len(para):
                part = para[start : start + chunk_size].strip()
                if part:
                    chunks.append(part)
                if start + chunk_size >= len(para):
                    break
                start += step
            continue

        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            flush(current)
            tail = current[-overlap:].strip() if overlap > 0 and len(current) > overlap else ""
            current = f"{tail}\n\n{para}".strip() if tail and len(tail) + len(para) + 2 <= chunk_size else para

    if current:
        flush(current)
    return chunks


def index_document_version(
    *,
    office_id: int,
    document_id: int,
    document_version_id: int,
    document_name: str,
    extracted_text: str,
) -> int:
    """Indexa os chunks da versão de um documento no pgvector. Retorna quantidade indexada."""
    if not is_rag_enabled() or not _database_url() or not resolve_embedding_provider():
        return 0
    chunks = chunk_text(extracted_text)
    if not chunks:
        return 0

    vectors: list[list[float]] = []
    for i in range(0, len(chunks), EMBED_BATCH_SIZE):
        batch = chunks[i : i + EMBED_BATCH_SIZE]
        vectors.extend(embed_texts(batch))

    conn = _connect()
    if conn is None:
        return 0
    try:
        with conn:
            with conn.cursor() as cur:
                # Mantém apenas os chunks da versão mais recente do documento para evitar duplicidade no RAG
                cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
                for idx, (content, vector) in enumerate(zip(chunks, vectors)):
                    cur.execute(
                        """
                        INSERT INTO document_chunks
                            (office_id, document_id, document_version_id, document_name, chunk_index, content, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (document_version_id, chunk_index)
                        DO UPDATE SET
                            office_id = EXCLUDED.office_id,
                            document_name = EXCLUDED.document_name,
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding
                        """,
                        (office_id, document_id, document_version_id, document_name, idx, content, vector),
                    )
        return len(chunks)
    finally:
        conn.close()


def delete_document_chunks(document_id: int) -> int:
    """Remove todos os chunks vetoriais de um documento."""
    if not is_rag_enabled() or not _database_url():
        return 0
    conn = _connect()
    if conn is None:
        return 0
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
                return cur.rowcount or 0
    finally:
        conn.close()


def search_similar(
    query_text: str,
    *,
    office_id: int | None,
    top_k: int | None = None,
    min_score: float | None = None,
) -> list[dict[str, Any]]:
    """Busca trechos semanticamente similares restritos ao escritório (office_id)."""
    if not is_rag_enabled() or office_id is None or not query_text.strip():
        return []
    if not _database_url() or not resolve_embedding_provider():
        return []

    k = top_k if top_k is not None else int(os.environ.get("RAG_TOP_K", str(DEFAULT_TOP_K)))
    threshold = (
        min_score
        if min_score is not None
        else float(os.environ.get("RAG_MIN_SCORE", str(DEFAULT_MIN_SCORE)))
    )

    try:
        q_vec = embed_query(query_text)
    except EmbeddingError as exc:
        logger.warning("RAG desativado nesta requisição (falha de embedding): %s", exc)
        return []

    conn = None
    try:
        conn = _connect()
        if conn is None:
            return []
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    document_id,
                    document_name,
                    chunk_index,
                    content,
                    1 - (embedding <=> %s::vector) AS score
                FROM document_chunks
                WHERE office_id = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (q_vec, office_id, q_vec, k),
            )
            rows = cur.fetchall()
        results = []
        for doc_id, doc_name, chunk_idx, content, score in rows:
            score_val = float(score) if score is not None else 0.0
            if score_val >= threshold:
                results.append(
                    {
                        "document_id": doc_id,
                        "document_name": doc_name,
                        "chunk_index": chunk_idx,
                        "content": content,
                        "score": round(score_val, 4),
                    }
                )
        return results
    except Exception as exc:
        logger.warning("Falha ao consultar pgvector para RAG: %s", exc)
        return []
    finally:
        if conn is not None:
            conn.close()


def health_info() -> dict[str, Any]:
    """Retorna diagnóstico do subsistema RAG/pgvector para GET /health."""
    enabled = is_rag_enabled()
    provider = resolve_embedding_provider()
    db_configured = bool(_database_url())
    pgvector_ready = False
    error: str | None = None

    if enabled and db_configured:
        conn = None
        try:
            conn = _connect()
            if conn is not None:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                    pgvector_ready = cur.fetchone() is not None
        except Exception as exc:
            error = str(exc)
        finally:
            if conn is not None:
                conn.close()

    return {
        "enabled": enabled,
        "embedding_provider": provider,
        "database_configured": db_configured,
        "pgvector_ready": pgvector_ready,
        "ready": bool(enabled and provider and pgvector_ready),
        **({"error": error} if error else {}),
    }
