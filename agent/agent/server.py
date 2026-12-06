"""Servidor HTTP do agente (FastAPI) usado pelo backend GED.

Endpoints:
    GET  /health            -> {status, providers_ok}
    POST /generate          -> gera a inicial a partir do JSON do caso
    POST /chat              -> aplica uma instrução de correção sobre o texto atual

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

from .generator import limpar_resposta, render_docx
from .models import Caso
from .prompt import CHAT_SYSTEM_PROMPT, SYSTEM_PROMPT, build_chat_prompt, build_user_prompt
from .providers import API_KEY_ENV, PROVIDERS, LLMError, get_provider

app = FastAPI(title="GED — Agente de Petição Inicial", version="1.0.0")

SHARED_SECRET = os.environ.get("AGENT_SHARED_SECRET", "")
DOCUMENT_SEPARATOR = "===DOCUMENTO==="


class GenerateRequest(BaseModel):
    case: dict = Field(..., description="JSON do caso (schema agent/models.py)")
    provider: str
    model: str | None = None
    temperature: float = 0.2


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


def _check_token(token: str | None) -> None:
    if SHARED_SECRET and token != SHARED_SECRET:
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


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "providers": {
            name: bool(os.environ.get(API_KEY_ENV[name])) for name in PROVIDERS
        },
    }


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
    try:
        texto = limpar_resposta(provider.chat(SYSTEM_PROMPT, build_user_prompt(caso)))
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not texto:
        raise HTTPException(status_code=502, detail="O modelo retornou resposta vazia.")
    return {"text": texto, "docx_base64": _docx_base64(texto), "provider": provider.name,
            "model": provider.model}


@app.post("/chat")
def chat(req: ChatRequest, x_agent_token: str | None = Header(default=None)) -> dict:
    _check_token(x_agent_token)
    try:
        provider = get_provider(req.provider, model=req.model, temperature=req.temperature)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    history = [m.model_dump() for m in req.history[-8:]]
    prompt = build_chat_prompt(req.current_text, req.instruction, history)
    try:
        raw = provider.chat(CHAT_SYSTEM_PROMPT, prompt)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    resumo, texto = _parse_chat_response(limpar_resposta(raw))
    if not texto:
        raise HTTPException(status_code=502, detail="O modelo retornou resposta vazia.")
    return {"reply": resumo, "text": texto, "docx_base64": _docx_base64(texto),
            "provider": provider.name, "model": provider.model}
