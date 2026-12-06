"""CLI do agente gerador de petição inicial.

Uso:
    python -m agent.cli run --provider deepseek --case examples/caso_exemplo.json \
        --out out/inicial.md --docx out/inicial.docx

    # listar seções exigidas / validar caso sem chamar LLM:
    python -m agent.cli validate --case examples/caso_exemplo.json
    python -m agent.cli template --out out/template.md   # template com placeholders

    # dry-run sem API key (só valida e monta o prompt):
    python -m agent.cli run --provider openai --case caso.json --dry-run
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .generator import gerar_inicial
from .models import Caso
from .prompt import SYSTEM_PROMPT, build_user_prompt
from .providers import PROVIDERS, LLMError, get_provider


def _load_caso(path: Path) -> Caso:
    import json

    raw = json.loads(path.read_text(encoding="utf-8"))
    try:
        return Caso.model_validate(raw)
    except Exception as exc:  # pydantic ValidationError
        print("❌ Caso inválido:", file=sys.stderr)
        print(exc, file=sys.stderr)
        sys.exit(2)


def cmd_run(args: argparse.Namespace) -> int:
    caso = _load_caso(Path(args.case))
    print(f"✅ Caso válido: {caso.reclamante.nome} × {caso.reclamada.razao_social}")
    print(f"   Teses: {len(caso.teses)} | Pedidos: {len(caso.pedidos)} | "
          f"Valor da causa: R$ {caso.valor_causa_final():,.2f}")

    if args.dry_run:
        prompt = build_user_prompt(caso)
        out = Path(args.out or "out/inicial_prompt.md")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("=== SYSTEM ===\n" + SYSTEM_PROMPT + "\n\n=== USER ===\n" + prompt,
                       encoding="utf-8")
        print(f"🔎 Dry-run: prompt montado em {out}")
        return 0

    provider = get_provider(args.provider, model=args.model, temperature=args.temperature)
    print(f"🤖 Provedor: {provider.name} (modelo {provider.model})")
    texto = gerar_inicial(
        caso,
        provider,
        destino_txt=Path(args.out) if args.out else None,
        destino_docx=Path(args.docx) if args.docx else None,
    )
    if args.out:
        print(f"📄 Petição salva em {args.out}")
    if args.docx:
        print(f"📄 Petição .docx salva em {args.docx}")
    print("\n" + texto)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    caso = _load_caso(Path(args.case))
    print("✅ Caso válido.")
    print(f"   Reclamante: {caso.reclamante.nome} (CPF {caso.reclamante.cpf})")
    print(f"   Reclamada:  {caso.reclamada.razao_social} (CNPJ {caso.reclamada.cnpj})")
    print(f"   Rito: {caso.rito.value} | Juízo 100% digital: {caso.juizo_100_digital}")
    print(f"   Teses: {', '.join(t.tipo.value for t in caso.teses)}")
    print(f"   Valor da causa: R$ {caso.valor_causa_final():,.2f}")
    return 0


def cmd_template(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(SYSTEM_PROMPT, encoding="utf-8")
    print(f"📄 Template/estrutura da peça salva em {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent.cli",
        description="Agente gerador de petição inicial trabalhista (modelo GED/inicial.docx)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="gera a petição via LLM")
    p_run.add_argument("--case", required=True, help="JSON do caso (ver examples/)")
    p_run.add_argument("--provider", required=True, choices=PROVIDERS,
                       help="openai | deepseek | gemini | claude")
    p_run.add_argument("--model", default=None, help="sobrescreve o modelo padrão do provedor")
    p_run.add_argument("--temperature", type=float, default=0.2)
    p_run.add_argument("--out", default=None, help="arquivo .md/.txt de saída")
    p_run.add_argument("--docx", default=None, help="arquivo .docx de saída (requer python-docx)")
    p_run.add_argument("--dry-run", action="store_true",
                       help="valida o caso e monta o prompt sem chamar a API")
    p_run.set_defaults(func=cmd_run)

    p_val = sub.add_parser("validate", help="valida o JSON do caso sem chamar LLM")
    p_val.add_argument("--case", required=True)
    p_val.set_defaults(func=cmd_validate)

    p_tpl = sub.add_parser("template", help="salva o template/estrutura da peça")
    p_tpl.add_argument("--out", default="out/template.md")
    p_tpl.set_defaults(func=cmd_template)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except LLMError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
