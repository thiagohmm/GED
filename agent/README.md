# Agente Gerador de Petição Initial Trabalhista (GED)

Agente em Python que gera uma **petição inicial trabalhista** no mesmo modelo do
[`inicial.docx`](../inicial.docx) do GED, usando qualquer um destes LLMs:

| Provedor   | `--provider` | Chave (env)            | Modelo padrão              |
|------------|--------------|------------------------|----------------------------|
| DeepSeek   | `deepseek`   | `DEEPSEEK_API_KEY`     | `deepseek-chat`            |
| OpenAI     | `openai`     | `OPENAI_API_KEY`       | `gpt-4o-mini`              |
| Gemini     | `gemini`     | `GEMINI_API_KEY`       | `gemini-3.8-flash`         |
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

Endpoints: `GET /health` · `POST /generate` `{case, provider, model?, office_id?, use_rag?, use_mcp?}` · `POST /chat`
`{current_text, instruction, history?, provider, model?, office_id?, use_rag?, use_mcp?}` (retorna `{reply, text, docx_base64, rag_chunks_used, mcp_tools_used}`) ·
`POST /rag/index` · `DELETE /rag/documents/{id}`.
Se `AGENT_SHARED_SECRET` estiver definido, envie o header `X-Agent-Token`.

## RAG com `pgvector` (acervo do escritório)

O agente indexa os documentos do GED na tabela `document_chunks` (migration `V3__pgvector_rag.sql`, PostgreSQL `pgvector/pgvector:pg16`) com isolamento estrito por `office_id`:

- `DATABASE_URL`: conexão PostgreSQL (ex.: `postgresql://ged:ged@postgres:5432/ged`)
- `RAG_ENABLED=true` (padrão)
- `EMBEDDING_PROVIDER=auto|openai|gemini` (`auto` usa `OPENAI_API_KEY` ou `GEMINI_API_KEY`)
- `EMBEDDING_MODEL`: opcional (`text-embedding-3-small` na OpenAI ou `gemini-embedding-001` no Gemini, 1536 dimensões)
- `RAG_TOP_K=5` e `RAG_MIN_SCORE=0.45`

## MCP do Jusbrasil (`mcp-dir/jusbrasil-mcp` / Legal MCP)

O agente suporta ferramentas jurídicas via **Model Context Protocol (MCP)** nos 4 provedores LLM (OpenAI, DeepSeek, Gemini e Claude):

- **Padrão (REST — Legal MCP da MCP.AI):** `MCP_LEGAL_TRANSPORT=rest`, `MCP_LEGAL_URL=https://api.mcp.ai/api/legal` e `MCP_LEGAL_TOKEN=sk_live_...`. Descobre automaticamente as 29 ferramentas via `GET /_openapi` e executa `POST` autenticado com Bearer token.
- **Modo Streamable HTTP:** `MCP_LEGAL_TRANSPORT=http` e `MCP_LEGAL_URL=https://api.mcp.ai/legal`.
- **Modo local (STDIO):** defina `MCP_LEGAL_TRANSPORT=stdio`, `MCP_LEGAL_COMMAND` e `MCP_LEGAL_ARGS` para executar um servidor MCP jurídico local (ex.: `jusbrasil-mcp` ou `mcp-juridico-brasil`).
- **Fallback gracioso:** se o servidor MCP estiver desligado (`MCP_ENABLED=false`) ou inacessível, o agente continua gerando e editando petições normalmente.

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
│   ├── models.py      # schema do caso (Pydantic) — campos obrigatórios/opcionais
│   ├── prompt.py      # prompts: geração (estrutura do inicial.docx) + chat + contexto RAG
│   ├── providers.py   # adapters OpenAI, DeepSeek, Gemini e Claude com tool calling
│   ├── embeddings.py  # cliente de embeddings (OpenAI / Gemini, 1536 dims)
│   ├── rag.py         # chunking, indexação e busca semântica no pgvector por office_id
│   ├── mcp_client.py  # cliente MCP (Streamable HTTP / STDIO) para mcp-dir/jusbrasil-mcp
│   ├── generator.py   # validação → LLM → limpeza → .md/.docx (uso via CLI)
│   ├── server.py      # servidor HTTP FastAPI usado pelo backend GED (generate/chat/rag)
│   └── cli.py         # CLI: run | validate | template | --dry-run
├── examples/
│   └── caso_exemplo.json   # caso real extraído do inicial.docx de referência
├── Dockerfile         # imagem do serviço agente (docker compose up -d agent)
└── requirements.txt
```
