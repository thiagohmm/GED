# Agente Gerador de Petição Initial Trabalhista (GED)

Agente em Python que gera uma **petição inicial trabalhista** no mesmo modelo do
[`inicial.docx`](../inicial.docx) do GED, usando qualquer um destes LLMs:

| Provedor   | `--provider` | Chave (env)            | Modelo padrão              |
|------------|--------------|------------------------|----------------------------|
| DeepSeek   | `deepseek`   | `DEEPSEEK_API_KEY`     | `deepseek-chat`            |
| OpenAI     | `openai`     | `OPENAI_API_KEY`       | `gpt-4o-mini`              |
| Gemini     | `gemini`     | `GEMINI_API_KEY`       | `gemini-2.0-flash`         |
| Claude     | `claude`     | `ANTHROPIC_API_KEY`    | `claude-sonnet-4-5`        |

O modelo padrão de cada provedor pode ser sobrescrito por env
(`AGENT_MODEL_DEEPSEEK`, `AGENT_MODEL_OPENAI`, `AGENT_MODEL_GEMINI`,
`AGENT_MODEL_CLAUDE`) ou pela flag `--model`.

## Como serviço HTTP (integração com o GED)

O backend GED chama o agente via HTTP (`agent/server.py`, FastAPI):

```bash
pip install -r requirements.txt
uvicorn agent.server:app --host 0.0.0.0 --port 8000
# ou: docker compose up -d agent (na raiz do repositório)
```

Endpoints: `GET /health` · `POST /generate` `{case, provider, model?}` · `POST /chat`
`{current_text, instruction, history?, provider, model?}` (retorna `{reply, text, docx_base64}`).
Se `AGENT_SHARED_SECRET` estiver definido, envie o header `X-Agent-Token`.

No GED: menu **Iniciais IA** (`/petitions`) ou API `POST /api/petitions/generate` e
`POST /api/petitions/documents/{id}/chat`. Configuração do backend:
`GED_PETITION_AGENT_URL`, `GED_PETITION_SHARED_SECRET`, `GED_PETITION_ENABLED`.

## Instalação

```bash
cd agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

```bash
# 1) Validar o JSON do caso (não chama o LLM)
python -m agent.cli validate --case examples/caso_exemplo.json

# 2) Ver o prompt/estrutura que será enviado ao LLM (dry-run, sem API key)
python -m agent.cli run --provider deepseek --case examples/caso_exemplo.json --dry-run

# 3) Gerar a petição (markdown + docx)
export DEEPSEEK_API_KEY=sk-...          # ou OPENAI_API_KEY / GEMINI_API_KEY / ANTHROPIC_API_KEY
python -m agent.cli run --provider deepseek \
    --case examples/caso_exemplo.json \
    --out out/inicial.md --docx out/inicial.docx
```

O arquivo `examples/caso_exemplo.json` contém um caso completo extraído do
`inicial.docx` de referência (reclamação com rescisão indireta + estabilidade
gestante + horas extras + dano moral).

## Dados que o agente precisa receber (JSON do caso)

Estrutura definida em `agent/models.py` (Pydantic). Resumo dos campos:

### 1. Endereçamento e partes
- `vara` (nº da Vara do Trabalho) e `cidade_comarca`
- `reclamante`: `nome`, `nacionalidade`, `estado_civil`, `rg`, `cpf`,
  `endereco` (logradouro/cidade/uf/cep), `email` e `telefone`
- `advogado`: `nome`, `oab`, `oab_uf`, `email`, `telefone`
- `reclamada`: `razao_social`, `cnpj`, `endereco`

### 2. Tramitação
- `rito`: `sumarissimo` | `ordinario`
- `juizo_100_digital` (bool) — seção "DO JUÍZO 100% DIGITAL"
- `gratuidade_justica` (bool)
- `expedicao_oficios`: ex. `["DRT", "INSS", "SRF", "CEF"]`

### 3. Vínculo empregatício (`emprego`)
`admissao`, `demissao` (nulo se contrato em aberto), `contrato_em_aberto`,
`funcao`, `atividades`, `ultimo_salario`, `jornada_contratual`, `escala`,
`intervalo_concedido`.

### 4. Teses de mérito (`teses[]`) — o coração da peça
Cada tese tem:
- `tipo`: `rescisao_indireta`, `multa_art_477`, `multa_art_467`,
  `estabilidade_gestante`, `horas_extras`, `intervalo_intrajornada`,
  `danos_morais`, `irrf_mes_a_mes`, `outro`
- `titulo`: título da seção (ex. "DO PEDIDO DE RESCISÃO INDIRETA")
- `narrativa`: **os fatos** — o LLM redige a fundamentação jurídica
- `fundamentos[]`: `descricao` (artigo/súmula), `citacao` (transcrição),
  `referencia` (nº de processo TST etc.)
- `valores_parcela` / `valor_total` (opcionais)

### 5. Pedidos (`pedidos[]`)
Cada item: `descricao` + `valor` → vira a alínea a), b), c)... da seção
"DO PEDIDO". `valor_causa` é somado automaticamente se omitido.

### 6. Extras
`local_assinatura`, `data` (padrão: hoje), `documentos_colacionados[]`,
`observacoes` (instruções livres ao redator).

## Como o GED consome o agente

1. O advogado preenche o JSON do caso na UI **Iniciais IA** (ou via API);
2. O backend GED chama `POST /generate` no agente e cria o `.docx` como um
   **Documento v1** na pasta escolhida (workflow `EDITANDO → EM_REVISAO →
   PRONTO_PARA_PROTOCOLO → PROTOCOLADO` continua valendo);
3. O chat (`/chat`) aplica correções pedidas pelo advogado e grava cada mudança
   como **nova versão** do documento (histórico, diff e revisão disponíveis);

## Estrutura do código

```
agent/
├── agent/
│   ├── models.py     # schema do caso (Pydantic) — campos obrigatórios/opcionais
│   ├── prompt.py     # prompts: geração (estrutura do inicial.docx) + chat de correção
│   ├── providers.py  # adapters OpenAI, DeepSeek, Gemini e Claude (HTTPS puro)
│   ├── generator.py  # validação → LLM → limpeza → .md/.docx (uso via CLI)
│   ├── server.py     # servidor HTTP FastAPI usado pelo backend GED (generate/chat)
│   └── cli.py        # CLI: run | validate | template | --dry-run
├── examples/
│   └── caso_exemplo.json   # caso real extraído do inicial.docx de referência
├── Dockerfile        # imagem do serviço agente (docker compose up -d agent)
└── requirements.txt
```
