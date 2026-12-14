# Segundo Cérebro

Sistema pessoal self-hosted para captura e consulta de notas e referências.
Markdown é a fonte da verdade; todo índice (em memória, ou Postgres/pgvector
quando habilitado) é derivado reconstruível.

## Estrutura de Pastas

```
segundo-cerebro/
├── brain/                  # Dados persistentes (criado automaticamente)
│   ├── raw/                # Capturas brutas (arquivos .md com frontmatter YAML)
│   └── wiki/               # Páginas da wiki (Markdown + index.md + log.md)
├── src/
│   ├── api/                # Aplicação FastAPI (uvicorn)
│   │   └── main.py
│   ├── core/
│   │   ├── storage.py      # Leitura/escrita, atomicidade, path guard, index.md
│   │   └── search_index.py # Interface SearchIndex + InMemorySearchIndex
│   ├── models.py           # Schemas Pydantic v2
│   └── config.py           # Único ponto de leitura de variáveis de ambiente
├── .env.example            # Variáveis de ambiente (EMBEDDER, POSTGRES_*, LLM_*)
├── requirements.txt        # Dependências (fastapi, uvicorn, pydantic, sentence-transformers, openai, unidecode, pytest)
├── .gitignore
└── docs/
    ├── spec.md
    ├── architecture.md
    └── adr/0001-embedder-canonico-e-indice-reconstruivel.md
```

## Endpoints

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/health` | Status do serviço (+ modelo e contagem do índice) |
| POST | `/capture` | Captura nota em `brain/raw/` (body: `{content, title?, tags?}`) |
| GET | `/wiki` | Lista páginas wiki + `index_content` |
| GET | `/wiki/{path}` | Lê página wiki (404 se inexistente) |
| PUT | `/wiki/{path}` | Cria/atualiza página wiki (body: `{content, summary}`, validado por `WikiPageRequest`) |
| GET | `/search` | Busca `?q=` em raw e wiki; `?mode=bm25\|vector\|hybrid` (default `hybrid`) |
| POST | `/search/reindex` | Reconstrói o índice a partir de `brain/` |

## Variáveis de ambiente

Copie `.env.example` para `.env` (ou exporte). O código lê tudo via `src/config.py`.

| Variável | Default | Uso |
|-----------|---------|-----|
| `EMBEDDER` | `fake` | `fake` (determinístico, sem rede) ou `sentence-transformer` (modelo e5-small) |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST`, `POSTGRES_PORT` | `sb_user`/`sb_pass_dev`/`segundo_cerebro`/`localhost`/`5432` | Postgres (pgvector, TASK-007) |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | `http://localhost:4000`/`sk-local-dev`/`omni` | Roteador LLM (compilação, TASK-005) |
| `BRAIN_DIR` | raiz do projeto + `/brain` | Diretório de dados |
| `MODE` | `dev` | Modo da aplicação |

## Status atual

Implementado (Fase 1 + parte da Fase 2):
- captura e wiki (manual), busca textual/híbrida em memória (BM25 + cosseno + RRF);
- escrita atômica (temp no mesmo diretório + rename), `id` UUID, colisão de
  filename no mesmo segundo não sobrescreve, guarda de path traversal;
- `ensure_dirs` cria `brain/raw/`, `brain/wiki/`, `index.md` e `log.md`;
- `PUT /wiki` valida o corpo com `WikiPageRequest` e regenera `index.md`;
- listagem recursiva da wiki (excluindo `index.md`/`log.md`);
- `search_brain` legado removido (uma única implementação de busca);
- testes isolados em `tmp_path` (sem `rmtree` no `brain/` real), incluindo
  os edge cases E1–E14 da spec (`docs/spec.md`).
- servidor MCP (TASK-006) em `src/mcp_server/server.py` — tools finas sobre
  `core/` (`capture_note`, `compile_raw_item`*, `list_wiki_pages`,
  `read_wiki_page`, `update_wiki_page`, `search_brain`, `audit_wiki`);
- Wiki Gardener (TASK-008) em `src/core/wiki_gardener.py` — auditoria de
  links quebrados, páginas órfãs/oversized e raws não compilados via
  `POST /wiki/audit`, mais concorrência otimista (SHA-256): edição com
  hash divergente retorna `409` e nunca sobrescreve silenciosamente.

Ainda não implementado (por design ou por gatilho): compilação por LLM
(TASK-005) e o **default** do Postgres/pgvector (TASK-007) — a tool MCP
`compile_raw_item` existe no contrato mas retorna erro explicativo. O código de `PgVectorSearchIndex` existe atrás da interface
`SearchIndex` (schema §3.3: `vector(384)`, FTS PT-BR, RRF com guarda
anti-contaminação; driver psycopg só neste módulo), mas não é promovido a
default porque o corpus real (`brain/raw/`) tem menos de 10 notas — ver
`docs/architecture.md` §6 e `docs/pgvector-bloqueio.md`.

## Execução Rápida

```bash
pip install -r requirements.txt

# Inicializa brain/raw/, brain/wiki/, brain/wiki/index.md e brain/wiki/log.md
python -c "from src.core.storage import ensure_dirs; ensure_dirs()"

# Subir a API FastAPI
uvicorn src.api.main:app --reload
```

## Testes

```bash
python3 -m pytest tests/ -q
```

Os testes usam diretórios temporários (`tmp_path`); não apagam os dados reais
de `brain/`.

## Servidor MCP

```bash
# stdio (Claude Desktop / Cursor)
python3 -m src.mcp_server.server
# ou como script
python3 src/mcp_server/server.py
```

Tools: `capture_note`, `compile_raw_item` (TASK-005 pendente), `list_wiki_pages`,
`read_wiki_page`, `update_wiki_page` (suporta `expected_sha256`), `search_brain`,
`audit_wiki`.
