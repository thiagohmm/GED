"""Geração de embeddings vetoriais para RAG no pgvector.

Suporta OpenAI (text-embedding-3-small) e Google Gemini (gemini-embedding-001),
ambos configurados para 1536 dimensões (compatível com vector(1536) na tabela
document_chunks). Quando EMBEDDING_PROVIDER=auto, escolhe o primeiro provedor
com chave configurada; se nenhum existir, desativa embeddings graciosamente.
"""

from __future__ import annotations

import os

import requests

DEFAULT_EMBEDDING_DIM = 1536
DEFAULT_OPENAI_EMBED_MODEL = "text-embedding-3-small"
DEFAULT_GEMINI_EMBED_MODEL = "gemini-embedding-001"


class EmbeddingError(RuntimeError):
    pass


def embedding_dim() -> int:
    try:
        return int(os.environ.get("EMBEDDING_DIM", str(DEFAULT_EMBEDDING_DIM)))
    except ValueError:
        return DEFAULT_EMBEDDING_DIM


def resolve_embedding_provider(preferred: str | None = None) -> str | None:
    """Resolve o provedor de embeddings ativo ('openai', 'gemini' ou None)."""
    raw = (preferred or os.environ.get("EMBEDDING_PROVIDER", "auto")).strip().lower()
    if raw in ("none", "off", "false", "disabled"):
        return None
    if raw == "openai":
        return "openai" if os.environ.get("OPENAI_API_KEY") else None
    if raw == "gemini":
        return "gemini" if os.environ.get("GEMINI_API_KEY") else None
    # auto
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    return None


def _embed_openai(texts: list[str], model: str, dim: int, timeout: int) -> list[list[float]]:
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        raise EmbeddingError("OPENAI_API_KEY não configurada para embeddings.")
    resp = requests.post(
        "https://api.openai.com/v1/embeddings",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={"model": model, "input": texts, "dimensions": dim},
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise EmbeddingError(f"openai embeddings: HTTP {resp.status_code} — {resp.text[:400]}")
    data = resp.json()
    try:
        items = sorted(data["data"], key=lambda item: item["index"])
        return [item["embedding"] for item in items]
    except (KeyError, TypeError) as exc:
        raise EmbeddingError(f"openai embeddings: resposta inesperada: {str(data)[:400]}") from exc


def _embed_gemini(texts: list[str], model: str, dim: int, timeout: int) -> list[list[float]]:
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        raise EmbeddingError("GEMINI_API_KEY não configurada para embeddings.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
    body = {
        "requests": [
            {
                "model": f"models/{model}",
                "content": {"parts": [{"text": t}]},
                "outputDimensionality": dim,
            }
            for t in texts
        ]
    }
    resp = requests.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json=body,
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise EmbeddingError(f"gemini embeddings: HTTP {resp.status_code} — {resp.text[:400]}")
    data = resp.json()
    try:
        return [item["values"] for item in data["embeddings"]]
    except (KeyError, TypeError) as exc:
        raise EmbeddingError(f"gemini embeddings: resposta inesperada: {str(data)[:400]}") from exc


def embed_texts(
    texts: list[str],
    *,
    provider: str | None = None,
    model: str | None = None,
    timeout: int = 60,
) -> list[list[float]]:
    """Gera embeddings para uma lista de textos em lote."""
    if not texts:
        return []
    resolved = resolve_embedding_provider(provider)
    if not resolved:
        raise EmbeddingError(
            "Nenhum provedor de embeddings configurado (defina OPENAI_API_KEY ou GEMINI_API_KEY)."
        )
    dim = embedding_dim()
    custom_model = (model or os.environ.get("EMBEDDING_MODEL", "")).strip()
    if resolved == "openai":
        return _embed_openai(texts, custom_model or DEFAULT_OPENAI_EMBED_MODEL, dim, timeout)
    if resolved == "gemini":
        return _embed_gemini(texts, custom_model or DEFAULT_GEMINI_EMBED_MODEL, dim, timeout)
    raise EmbeddingError(f"Provedor de embeddings não suportado: {resolved}")


def embed_query(text: str, *, provider: str | None = None, model: str | None = None) -> list[float]:
    vectors = embed_texts([text], provider=provider, model=model)
    return vectors[0]
