"""Geração da petição: valida o caso, consulta o LLM e renderiza o resultado.

Saídas: `.md` (ou .txt) sempre; `.docx` opcional (requer python-docx).
"""

from __future__ import annotations

import re
from pathlib import Path

from .models import Caso
from .prompt import SYSTEM_PROMPT, build_user_prompt
from .providers import Provider


def limpar_resposta(texto: str) -> str:
    """Remove cercas de código e marcadores markdown que o LLM por vezes insere."""
    texto = texto.strip()
    texto = re.sub(r"^```[a-zA-Z]*\n", "", texto)
    texto = re.sub(r"\n```$", "", texto)
    # remove eventuais títulos markdown e negrito
    texto = re.sub(r"^#{1,6}\s*", "", texto, flags=re.MULTILINE)
    texto = texto.replace("**", "")
    return texto.strip()


_SECAO_RE = re.compile(
    r"^(DO|DA|DAS|DE|DOS)\s+[A-ZÁÀÂÃÉÊÍÓÔÕÚÜÇ0-9][A-ZÁÀÂÃÉÊÍÓÔÕÚÜÇ0-9\s/\.\-\(\)ºª]+$"
)


def _eh_titulo_de_secao(linha: str) -> bool:
    linha = linha.strip()
    return bool(linha) and linha.isupper() and _SECAO_RE.match(linha) is not None


def render_docx(texto: str, destino: Path) -> Path:
    """Converte o texto da petição em .docx com títulos de seção em negrito.

    Requer: pip install python-docx
    """
    try:
        from docx import Document as DocxDocument
        from docx.shared import Pt
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "Para gerar .docx instale a dependência: pip install python-docx"
        ) from exc

    doc = DocxDocument()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    for bloco in texto.split("\n\n"):
        bloco = bloco.strip()
        if not bloco:
            continue
        if _eh_titulo_de_secao(bloco):
            p = doc.add_paragraph()
            run = p.add_run(bloco)
            run.bold = True
        else:
            doc.add_paragraph(bloco)
    doc.save(destino)
    return destino


def gerar_inicial(
    caso: Caso,
    provider: Provider,
    destino_txt: Path | None = None,
    destino_docx: Path | None = None,
) -> str:
    """Valida o caso, chama o LLM e salva o resultado. Retorna o texto da peça."""
    # valida novamente (caso pode ter vindo de JSON externo sem pasar pelo CLI)
    caso = Caso.model_validate(caso.model_dump())

    user_prompt = build_user_prompt(caso)
    texto = limpar_resposta(provider.chat(SYSTEM_PROMPT, user_prompt))

    if destino_txt:
        destino_txt.parent.mkdir(parents=True, exist_ok=True)
        destino_txt.write_text(texto + "\n", encoding="utf-8")
    if destino_docx:
        destino_docx.parent.mkdir(parents=True, exist_ok=True)
        render_docx(texto, destino_docx)
    return texto
