# Architecture — Segundo Cérebro

> **Papel:** arquitetura técnica e plano fatiado em tasks ordenadas, a partir
> do código real (2026-12-13). Complementa `docs/spec.md` (regras/aceite) e
> `docs/adr/0001` (embedder canônico). **Status:** `review_required`.
> Nenhum código de aplicação nesta entrega.

---

## 1. Stack (atual → alvo)

| Camada | Atual (real) | Alvo aprovado no PRD/ADR |
|---|---|---|
| Linguagem/runtime | Python 3.12 (evidência: `__pycache__` cpython-312) | Python 3.11+ |
| API | FastAPI + Uvicorn, Pydantic v2 | idem |
| Armazenamento (fonte) | Filesystem Markdown + frontmatter YAML (`brain/raw`, `brain/wiki`) | idem — permanente |
| Busca | `InMemorySearchIndex`: BM25 próprio + cosseno + RRF | mesma interface sobre pgvector (condicional, ver §6) |
| Embeddings | `FakeEmbedder` (testes/default) / `multilingual-e5-small` via sentence-transformers (código pronto, **dep. ausente**) | e5-small canônico (ADR 0001) |
| LLM (compilação) | ❌ inexistente | SDK `openai` (`AsyncOpenAI`) contra roteador OpenAI-compatível via env (`LLM_BASE_URL/LLM_API_KEY/LLM_MODEL`) |
| MCP | ❌ inexistente | FastMCP (stdio/SSE) adaptando o `core/` |
| Banco | ❌ nenhum em uso (`docker-compose.yml` só sobe `pgvector/pgvector:pg16`) | Postgres 16 + pgvector, atrás de `SearchIndex` |
| Testes | pytest + pytest-mock + TestClient (51 verdes) | idem, com diretório temporário isolado |

**Dependências faltantes hoje** (declarar na TASK-001): `sentence-transformers`,
`openai`, `unidecode` (hoje só fallback silencioso em `storage.py`), e — só na
task de pgvector — driver Postgres (`psycopg` v3).

## 2. Topologia atual (assistente textual)

```mermaid
flowchart LR
    subgraph Cliente
      A[REST / scripts]
      B[Agentes via MCP<br/>ainda não existe]
    end
    subgraph App[FastAPI - src/api/main.py]
      API[Endpoints<br/>/health /capture /wiki /search /search/reindex]
      API -->|chama| CORE[src/core/]
    end
    CORE --> STO[storage.py<br/>Markdown em brain/]
    CORE --> IDX[search_index.py<br/>SearchIndex protocol]
    IDX --> MEM[InMemorySearchIndex<br/>BM25 + vetor + RRF]
    MEM --> EMB{Embedder}
    EMB -->|default fake| FK[FakeEmbedder]
    EMB -->|EMBEDDER=sentence-transformer| E5[e5-small 384d]
    STO --> FS[(brain/raw + brain/wiki<br/>fonte da verdade)]
    B -.->|futuro: tools finas| CORE
    API -.->|futuro: POST /compile| LLM[llm_client + wiki_engine<br/>ainda não existem]
    LLM -.-> GR[(OmniRoute/LiteLLM/Ollama<br/>via env)]
    IDX -.->|futuro, condicional| PG[(Postgres + pgvector<br/>docker-compose já pronto)]
```

Princípio preservado em todas as fases: **o Markdown é a fonte; todo índice
(banco ou memória) é derivado reconstruível** (ADR 0001 §5). Trocar de
implementação de índice nunca toca nos arquivos.

## 3. Modelo de dados

### 3.1 Filesystem (vigente — é o schema real)

```
brain/
  raw/<YYYY-MM-DD_HHMMSS>_<slug>.md      # nota bruta imutável
  wiki/<slug>.md                         # página compilada/manual
  wiki/index.md                          # índice mestre (gerado)
  wiki/log.md                            # log append-only
```

Frontmatter YAML da nota bruta (atual → alvo entre colchetes):

```yaml
id: <uuid>            # hoje: str(hash(path)) — instável, corrigir (spec R5)
created_at: <ISO-8601 UTC>
source: capture       # api | mcp | web (futuro)
tags: [..]
compiled: false       # alvo: campo do PRD RF01, ainda ausente no código
```

Páginas wiki: Markdown puro; frontmatter opcional (só `title` é lido, em
`list_wiki_pages`).

### 3.2 Índice em memória (vigente)

- `_IndexedDocument(source_type, source_path, doc_hash, chunks[])`
- `_Chunk(source_type, source_path, title, text, tags, embedding[384], chunk_index)`
- `doc_hash`: SHA-256 de `title + conteúdo canônico + tags ordenadas`
  (reindexação idempotente — inalterado = zero embeddings novos).
- Chunking: por parágrafos, janela conservadora de 1200 chars.

### 3.3 Postgres/pgvector (alvo — só quando disparado o gatilho do §6)

Mesma forma lógica, persistida. Uma linha por chunk; **um `embedding_model`
por índice** (coluna `vector(384)` para o e5-small):

```sql
documents(
  source_type text CHECK (source_type IN ('raw','wiki')),
  source_path text, title text, tags text[], doc_hash text,
  embedding_model text,           -- 'intfloat/multilingual-e5-small'
  updated_at timestamptz, PRIMARY KEY (source_type, source_path))

chunks(
  source_type text, source_path text, chunk_index int,
  text text, embedding vector(384), embedding_model text,
  PRIMARY KEY (source_type, source_path, chunk_index),
  FOREIGN KEY (source_type, source_path) REFERENCES documents)
-- BM25 vira FTS (tsvector em PT) na mesma tabela; híbrido = RRF sobre
-- top-K FTS + top-K vector, com a mesma guarda anti-contaminação da spec R14.
```

Troca de embedder = `TRUNCATE` + reindexação total a partir de `brain/`
(R16). Nunca misturar dimensões/modelos no mesmo índice.

## 4. Contratos de API

### 4.1 Vigentes (implementados e testados)

| Método/Rota | Request | Response | Erros |
|---|---|---|---|
| `GET /health` | — | `{status, search_index:{model, documents}}` | — |
| `POST /capture` | `{content*, title="", tags=[]}` | `CaptureResponse{id, created_at, file_path, source, tags}` | `422` content vazio |
| `GET /wiki` | — | `WikiIndex{pages:[{path, created_at, title?}], index_content}` | — |
| `GET /wiki/{path}` | path relativo em `wiki/` | `WikiPage{path, content, metadata}` | `404` inexistente |
| `PUT /wiki/{path}` | `{content, summary}` (**hoje `dict` livre — alvo: `WikiPageRequest`**) | `WikiPage` | `404` (só path traversal, após R9) |
| `GET /search?q=&mode=hybrid` | `mode ∈ bm25\|vector\|hybrid` | `{raw: SearchResult[], wiki: SearchResult[]}` ordenado por RRF | `422` mode inválido |
| `POST /search/reindex` | — | `{indexed, skipped, removed, model}` | — |

`SearchResult = {source: raw\|wiki, path, snippet, matched_terms[], score}`.
Specs de regra: `docs/spec.md` R1–R17.

### 4.2 Alvo (a implementar — TASK-005/006)

| Método/Rota | Request | Response |
|---|---|---|
| `POST /compile/{raw_id}` | — (lê `raw/` + `wiki/index.md`) | `{page_path, created\|updated, raw_id}`; falha do LLM ⇒ `502`, nada persistido |
| `POST /capture` + `auto_compile: bool=false` | campo novo em `CaptureRequest` | idem + disparo opcional da compilação |

Tools MCP (adaptadores finos sobre `core/`, spec R21): `capture_note`,
`compile_raw_item`, `list_wiki_pages`, `read_wiki_page`, `update_wiki_page`,
`search_brain` — assinaturas conforme PRD RF05.

### 4.3 Variáveis de ambiente (contrato)

| Var | Hoje | Alvo |
|---|---|---|
| `EMBEDDER` | `fake` (default) \| `sentence-transformer` — **ausente do `.env.example`** | documentar; default `fake` fora de produção |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | só no `.env.example` (nada lê) | lidas pelo `llm_client` (TASK-005) |
| `POSTGRES_USER/PASSWORD/DB` | usados pelo compose | lidos pelo `PgVectorSearchIndex` (TASK-007) |
| `BRAIN_DIR` | comentada no example; código usa caminho fixo relativo à raiz | `src/config.py` centraliza (TASK-002) |

## 5. Fronteiras de código (alvo, a partir do atual)

```
src/
  config.py            # NOVO (TASK-002): paths, embedder, LLM, Postgres — único leitor de env
  models.py            # existente: + auto_compile, CompileResponse
  llm_client.py        # NOVO (TASK-005): AsyncOpenAI com base_url do env
  core/
    storage.py         # existente: + escrita atômica, path guard, UUID, compiled flag
    search_index.py    # existente: + PgVectorSearchIndex atrás do mesmo Protocol (TASK-007)
    wiki_engine.py     # NOVO (TASK-005): compilação incremental (prompt, index/log, flag)
  api/main.py          # existente: + POST /compile/{raw_id}
  mcp_server/server.py # NOVO (TASK-006): FastMCP, tools delegando ao core/
```

Invariantes: API e MCP **nunca** duplicam regra — só `core/` conhece
filesystem/índice/LLM. Testes dependem só dos Protocols (`Embedder`,
`SearchIndex`) e de fakes injetáveis.

## 6. Gatilho para promover pgvector (decisão registrada, não automática)

Só implementar `PgVectorSearchIndex` (TASK-007) quando **todos** valerem:
(a) `brain/` populado com ≥ 10–20 notas reais do usuário; (b) re-medição no
harness de `spikes/` com consultas reais; (c) critério do ADR 0001 §7 —
híbrido com `MRR@10 ≥` baseline textual e `Hit@3 ≥ 0.8`, ou entregar só
FTS melhorado. Até lá, `InMemorySearchIndex` é a implementação oficial.

---

## 7. Plano de tasks ordenado

Ordem = dependência. Cada task termina com a suíte verde (`pytest`)
e não reabre trabalho anterior.

### TASK-001 — Higiene de entrega (repo, deps, docs)
- Declarar deps reais em `requirements.txt`: `sentence-transformers`,
  `openai`, `unidecode` (remover fallback silencioso ou mantê-lo testado).
- Completar `.env.example`: `EMBEDDER`, `POSTGRES_*`.
- Corrigir `README.md`: endpoints reais (`/search?mode=`, `/search/reindex`),
  estado MCP/LLM/pgvector honestos.
- Primeiro commit + remote GitHub (decisão humana: nome/visibilidade).
- **Aceite:** instalação limpa roda a API com `EMBEDDER=sentence-transformer`
  sem `ImportError`; README reflete o código.

### TASK-002 — Configuração centralizada (`src/config.py`)
- Único ponto de leitura de env (paths `BRAIN_DIR`, embedder, LLM, Postgres,
  modelo e5); `storage.py`/`main.py` passam a consumir o módulo.
- **Aceite:** nenhum `os.getenv`/path hardcoded fora de `config.py`; testes verdes.

### TASK-003 — Integridade do armazenamento
- Escrita atômica (temp no mesmo dir + `os.replace`) em captura e wiki.
- `id` da captura = UUID4; nome de arquivo à prova de colisão no mesmo segundo.
- Guarda de path traversal em leitura/escrita wiki (resolver dentro de `wiki/`).
- `ensure_dirs()` cria `index.md`/`log.md`; `PUT /wiki` regenera `index.md`;
  `index.md` fora de páginas/busca; listagem wiki recursiva.
- **Aceite:** testes novos para E2/E9 da spec; crash simulado não corrompe página.

### TASK-004 — Consolidação da busca e isolamento dos testes
- Remover `storage.search_brain` legado (API já usa o `SearchIndex`) ou fazê-lo delegar.
- Validar corpo do `PUT /wiki` com `WikiPageRequest`.
- Testes rodam sobre `tmp_path`/fixture com `BRAIN_DIR` temporário — **nunca**
  `rmtree` no `brain/` real.
- **Aceite:** uma única implementação de busca; suíte não toca dados reais.

### TASK-005 — Compilação incremental por LLM (`llm_client.py` + `wiki_engine.py`)
- Cliente OpenAI-compatível via env; prompt estruturado (criar vs. atualizar
  usando `index.md`, citação da fonte, `[[wikilinks]]`).
- Persistência atômica + `index.md` + `log.md` + flag `compiled: true` no raw;
  falha do LLM ⇒ nada persistido (spec R19).
- `POST /compile/{raw_id}` e `auto_compile` em `/capture`; frontmatter ganha
  `compiled` (TASK-003 já reserva o campo).
- **Aceite:** testes com LLM mockado cobrindo criar/atualizar/falhar;
  compilação idempotente em reexecução.

### TASK-006 — Servidor MCP (`src/mcp_server/server.py`)
- FastMCP (stdio/SSE) com as 6 tools do PRD, delegando 100% ao `core/`
  (spec R21); `capture_note` com `auto_compile=True` por default no MCP.
- Instruções de registro (Claude Desktop/Cursor) no `README.md`.
- **Aceite:** tools equivalem às rotas REST nos mesmos cenários de teste.

### TASK-007 — pgvector sob demanda (condicional ao §6)
- `PgVectorSearchIndex` implementando o mesmo `SearchIndex` (schema §3.3,
  FTS PT-BR + `vector(384)`, RRF com guarda R14); driver `psycopg` só aqui.
- Reindexação total a partir de `brain/` na troca de modelo; paridade de
  resultados com a implementação em memória no harness dos spikes.
- **Aceite:** mesmo contrato de testes da TASK-004 sem adapter; critério do
  ADR 0001 §7 medido com corpus real antes de virar default.

### TASK-008 — Wiki Gardener: auditoria e manutenção (Fase 4 do PRD)
- Rotina (endpoint/agente MCP): links `[[...]]` quebrados, páginas órfãs,
  páginas grandes demais, raws antigos não compilados.
- Concorrência otimista: `ETag`/SHA-256 na edição de páginas (PRD Fase 4).
- **Aceite:** relatório de auditoria determinístico nos testes; conflito de
  edição simultânea retorna `409`, nunca sobrescreve silenciosamente.

---

## 8. Riscos técnicos registrados

| Risco | Onde | Mitigação |
|---|---|---|
| Embedder real quebra em instalação limpa (dep. ausente) | `requirements.txt` | TASK-001 |
| Perda/corrupção de escrita sem atomicidade | `storage.py` | TASK-003 |
| Path traversal via `{path:path}` expõe/escreve fora de `wiki/` | API atual | TASK-003 (antes de qualquer exposição de rede) |
| Testes apagam o `brain/` real do usuário | `tests/test_api.py::setup_function` | TASK-004 — tratar como urgente |
| Híbrido degradar abaixo do BM25 com corpus real | `search_index.py` | Guarda R14 já vigente; re-medição no gatilho do §6 |
| LLM gerar página referenciando fonte errada | TASK-005 (futuro) | Citação obrigatória no prompt; raw permanece fonte auditável |
| Sem auth em API self-hosted | desenho | Assumido uso local/loopback; registrar antes de expor |
