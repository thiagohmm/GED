"""Servidor HTTP do agente (FastAPI) usado pelo backend GED.

Endpoints:
    GET    /health                  -> {status, providers, rag, mcp}
    POST   /generate                -> gera a inicial a partir do JSON do caso (com RAG + MCP)
    POST   /chat                    -> aplica uma instrução de correção sobre o texto atual (com RAG + MCP)
    POST   /rag/index               -> indexa versão de documento no pgvector
    DELETE /rag/documents/{doc_id}  -> remove chunks vetoriais de um documento

Segurança: se a env AGENT_SHARED_SECRET estiver definida, toda requisição deve
trazer o header X-Agent-Token com o mesmo valor (o backend GED faz isso via
ged.petition.shared-secret).

Execução:
    uvicorn agent.server:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import base64
import io
import os
import re

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import rag
from .generator import limpar_resposta
from .mcp_client import legal_mcp_client
from .models import Caso
from .prompt import CHAT_SYSTEM_PROMPT, SYSTEM_PROMPT, build_chat_prompt, build_user_prompt
from .providers import API_KEY_ENV, PROVIDERS, LLMError, get_provider

app = FastAPI(title="GED — Agente de Petição Inicial", version="2.0.0")

SHARED_SECRET = os.environ.get("AGENT_SHARED_SECRET", "")
DOCUMENT_SEPARATOR = "===DOCUMENTO==="


def _max_tool_rounds() -> int:
    try:
        return max(1, int(os.environ.get("MCP_MAX_TOOL_ROUNDS", "6")))
    except ValueError:
        return 6


class GenerateRequest(BaseModel):
    case: dict = Field(..., description="JSON do caso (schema agent/models.py)")
    provider: str
    model: str | None = None
    temperature: float = 0.2
    office_id: int | None = None
    use_rag: bool = True
    use_mcp: bool = True


class ChatMessage(BaseModel):
    role: str = Field(..., description="user | assistant")
    content: str


class ChatRequest(BaseModel):
    current_text: str = Field(..., min_length=10, description="Texto atual da petição")
    instruction: str = Field(..., min_length=1, description="Instrução de correção do advogado")
    history: list[ChatMessage] = Field(default_factory=list)
    provider: str
    model: str | None = None
    temperature: float = 0.2
    office_id: int | None = None
    use_rag: bool = True
    use_mcp: bool = True


class RagIndexRequest(BaseModel):
    office_id: int
    document_id: int
    document_version_id: int
    document_name: str
    extracted_text: str


def _check_token(token: str | None) -> None:
    secret = os.environ.get("AGENT_SHARED_SECRET", SHARED_SECRET)
    if secret and token != secret:
        raise HTTPException(status_code=401, detail="Token do agente invalido.")


def _docx_base64(texto: str) -> str:
    try:
        from docx import Document as DocxDocument
        from docx.shared import Pt

        doc = DocxDocument()
        style = doc.styles["Normal"]
        style.font.name = "Times New Roman"
        style.font.size = Pt(12)
        section_re = re.compile(
            r"^(DO|DA|DAS|DE|DOS)\s+[A-ZÁÀÂÃÉÊÍÓÔÕÚÜÇ0-9][A-ZÁÀÂÃÉÊÍÓÔÕÚÜÇ0-9\s/\.\-\(\)ºª]+$"
        )
        for bloco in texto.split("\n\n"):
            bloco = bloco.strip()
            if not bloco:
                continue
            par = doc.add_paragraph()
            if bloco.isupper() and section_re.match(bloco):
                par.add_run(bloco).bold = True
            else:
                par.add_run(bloco)
        buffer = io.BytesIO()
        doc.save(buffer)
        return base64.b64encode(buffer.getvalue()).decode("ascii")
    except ImportError as exc:
        raise HTTPException(status_code=500, detail="python-docx nao instalado no agente.") from exc


def _parse_chat_response(texto: str) -> tuple[str, str]:
    """Retorna (resumo, texto_do_documento) a partir do formato RESUMO/===DOCUMENTO===."""
    match = re.search(rf"RESUMO:\s*(.*?)\s*{DOCUMENT_SEPARATOR}\s*(.*)", texto, re.DOTALL)
    if not match:
        return "Documento atualizado.", texto.strip()
    resumo = match.group(1).strip() or "Documento atualizado."
    return resumo, match.group(2).strip()


def _build_case_rag_query(caso: Caso) -> str:
    parts = [f"{t.titulo}: {t.narrativa[:300]}" for t in caso.teses]
    if caso.observacoes:
        parts.append(caso.observacoes[:200])
    return "\n".join(parts)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "providers": {
            name: bool(os.environ.get(API_KEY_ENV[name])) for name in PROVIDERS
        },
        "rag": rag.health_info(),
        "mcp": legal_mcp_client.health_info(),
    }


@app.post("/rag/index")
def rag_index(req: RagIndexRequest, x_agent_token: str | None = Header(default=None)) -> dict:
    _check_token(x_agent_token)
    try:
        count = rag.index_document_version(
            office_id=req.office_id,
            document_id=req.document_id,
            document_version_id=req.document_version_id,
            document_name=req.document_name,
            extracted_text=req.extracted_text,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao indexar documento no pgvector: {exc}") from exc
    return {"document_id": req.document_id, "chunks_indexed": count}


@app.delete("/rag/documents/{document_id}")
def rag_delete(document_id: int, x_agent_token: str | None = Header(default=None)) -> dict:
    _check_token(x_agent_token)
    try:
        removed = rag.delete_document_chunks(document_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao remover chunks no pgvector: {exc}") from exc
    return {"document_id": document_id, "chunks_removed": removed}


@app.post("/generate")
def generate(req: GenerateRequest, x_agent_token: str | None = Header(default=None)) -> dict:
    _check_token(x_agent_token)
    try:
        caso = Caso.model_validate(req.case)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Caso invalido: {exc}") from exc
    try:
        provider = get_provider(req.provider, model=req.model, temperature=req.temperature)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    rag_hits = (
        rag.search_similar(_build_case_rag_query(caso), office_id=req.office_id)
        if req.use_rag and req.office_id is not None
        else []
    )
    user_prompt = build_user_prompt(caso, rag_context=rag_hits)
    mcp_tools = legal_mcp_client.list_tools_sync() if req.use_mcp else []

    try:
        raw_text, tools_used = provider.chat_with_tools(
            SYSTEM_PROMPT,
            user_prompt,
            mcp_tools,
            legal_mcp_client.call_tool_sync,
            max_rounds=_max_tool_rounds(),
        )
        texto = limpar_resposta(raw_text)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not texto:
        raise HTTPException(status_code=502, detail="O modelo retornou resposta vazia.")
    return {
        "text": texto,
        "docx_base64": _docx_base64(texto),
        "provider": provider.name,
        "model": provider.model,
        "rag_chunks_used": len(rag_hits),
        "mcp_tools_used": tools_used,
    }


@app.post("/chat")
def chat(req: ChatRequest, x_agent_token: str | None = Header(default=None)) -> dict:
    _check_token(x_agent_token)
    try:
        provider = get_provider(req.provider, model=req.model, temperature=req.temperature)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    rag_hits = (
        rag.search_similar(req.instruction, office_id=req.office_id)
        if req.use_rag and req.office_id is not None
        else []
    )
    history = [m.model_dump() for m in req.history[-8:]]
    prompt = build_chat_prompt(req.current_text, req.instruction, history, rag_context=rag_hits)
    mcp_tools = legal_mcp_client.list_tools_sync() if req.use_mcp else []

    try:
        raw, tools_used = provider.chat_with_tools(
            CHAT_SYSTEM_PROMPT,
            prompt,
            mcp_tools,
            legal_mcp_client.call_tool_sync,
            max_rounds=_max_tool_rounds(),
        )
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    resumo, texto = _parse_chat_response(limpar_resposta(raw))
    if not texto:
        raise HTTPException(status_code=502, detail="O modelo retornou resposta vazia.")
    return {
        "reply": resumo,
        "text": texto,
        "docx_base64": _docx_base64(texto),
        "provider": provider.name,
        "model": provider.model,
        "rag_chunks_used": len(rag_hits),
        "mcp_tools_used": tools_used,
    }
