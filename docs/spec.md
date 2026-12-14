# Spec — Segundo Cérebro

> **Papel deste documento:** spec funcional do estado real do projeto em
> 2026-12-13, derivada da análise do repositório (`src/`, `tests/`, `docs/PRD.MD`,
> `docs/adr/0001`, `spikes/`, `brain/`, `docker-compose.yml`).
> **Status:** `review_required` — aguarda aprovação humana antes de qualquer
> implementação. Nenhum código de aplicação faz parte desta entrega.
> **Fontes:** `docs/PRD.MD` (intenção original), `GLOSSARY.md` (vocabulário),
> código e testes atuais (realidade). Onde PRD e código divergem, esta spec
> registra a divergência como gap — não a esconde.

---

## 1. Objetivo

Sistema **pessoal, self-hosted e gratuito** de gestão de conhecimento, com
dois núcleos desacoplados e acessíveis por REST (FastAPI) e, futuramente,
por MCP (agentes/IDEs):

1. **Segundo Cérebro (captura/memória)** — capturar rápido texto/Markdown em
   `brain/raw/` (fonte bruta, imutável) e consultar por busca textual e
   semântica.
2. **LLM-Wiki (conhecimento compilado)** — páginas sintetizadas e interligadas
   em `brain/wiki/` com `index.md` e `log.md`, geradas a partir de `raw/`
   por LLM via roteador compatível com OpenAI (OmniRoute/LiteLLM/Ollama).

**Fora de escopo desta spec:** multi-usuário/autenticação, UI web, sincronização
remota, nuvem paga. Uso presumido: um usuário, uma máquina.

---

## 2. Estado real encontrado (baseline 2026-12-13)

| Área | Estado real | Evidência |
|---|---|---|
| Captura em `brain/raw/` com frontmatter YAML | ✅ Implementado | `src/core/storage.py::capture_note`, `POST /capture` |
| Listar/ler/criar-atualizar wiki manualmente | ✅ Implementado | `list_wiki_pages`, `read_wiki_page`, `update_wiki_page`, `GET/PUT /wiki` |
| Índice `index.md` / log `log.md` | ⚠️ Parcial | `generate_index()` existe mas **nunca é chamado**; `ensure_dirs()` não cria `index.md`/`log.md`; log só é escrito em `PUT /wiki` |
| Busca textual | ✅ Implementado (duas vias) | `storage.search_brain` (legado, **sem uso pela API**) e índice novo |
| Busca híbrida em memória (BM25 + vetor + RRF) | ✅ Implementado (Fase 2 inicial) | `src/core/search_index.py`, `GET /search?mode=bm25\|vector\|hybrid`, `POST /search/reindex` |
| Embedder real `multilingual-e5-small` | ⚠️ Código existe, dependência falta | `SentenceTransformerEmbedder` com import preguiçoso; `sentence-transformers` **não está em `requirements.txt`** |
| Compilação incremental por LLM (`wiki_engine`, `llm_client`, `POST /compile/{raw_id}`, `auto_compile`, flag `compiled`) | ❌ Não implementado | Nenhum arquivo, rota ou campo correspondente em `src/` |
| Servidor MCP (`mcp_server/server.py`, 6 tools do PRD) | ❌ Não implementado | Diretório inexistente |
| PostgreSQL + pgvector | ❌ Não implementado | `docker-compose.yml` sobe só o banco; nenhum driver/código usa `PgVectorSearchIndex` (só citada em comentário) |
| `src/config.py` (env centralizado) | ❌ Não implementado | Config via `os.getenv` pontual (`EMBEDDER`) + constantes em código |
| Escrita atômica em arquivo | ❌ Não implementado | PRD §2 exige temp+rename; `storage.py` usa `write_text` direto |
| Testes | ✅ 51 passando (`python3 -m pytest tests/ -q`) | `test_storage`, `test_models`, `test_api`, `test_search_index` |
| Corpus real do usuário | ❌ Inexistente | `brain/raw/` vazio; `brain/wiki/` só placeholders de 23–28 bytes |
| Git/GitHub | ❌ Sem commits, sem remote | `git log` vazio; tudo untracked |

**Leitura:** Fase 1 (captura + wiki manual + busca) está entregue. Fase 2
está entregue **como índice em memória atrás da interface `SearchIndex`**
(ADR 0001), não como pgvector. O coração prometido no PRD — **compilação
por LLM e acesso MCP — ainda não existe.**

---

## 3. Regras de negócio

### 3.1 Captura (`brain/raw/`)
- **R1.** Toda captura vira **um arquivo** `YYYY-MM-DD_HHMMSS_<slug>.md` em
  `brain/raw/`, com frontmatter YAML (`id`, `created_at` ISO-8601 UTC,
  `source`, `tags`) seguido do conteúdo Markdown verbatim.
- **R2.** `content` é obrigatório e não-vazio (`min_length=1`); `title` é
  opcional (fallback: slug dos 50 primeiros caracteres do conteúdo);
  `tags` default `[]`. *(Já implementado — `CaptureRequest`.)*
- **R3.** `raw/` é **imutável**: nada regrava uma nota bruta depois de criada,
  exceto a marcação `compiled: true` após compilação bem-sucedida (PRD RF01/RF02).
- **R4.** A captura **nunca falha por causa do embedding**: o arquivo é a
  fonte da verdade; falha de indexação é logada e corrigida na próxima
  reindexação. *(Já implementado em `POST /capture`.)*
- **R5 (gap a corrigir).** `id` atual é `str(hash(file_path))` — instável
  entre processos (hash de string é randomizado) e sem unicidade garantida.
  Deve virar UUID4 (ou equivalente estável). Colisão de filename no mesmo
  segundo com mesmo slug **não pode sobrescrever** silenciosamente.

### 3.2 Wiki (`brain/wiki/`)
- **R6.** Páginas wiki são Markdown nomeados por slug/caminho relativo;
  leitura por caminho inexistente → `404` com detalhe.
- **R7.** Toda criação/atualização via API registra **uma linha append-only**
  em `brain/wiki/log.md` (timestamp, resumo, caminho) e **atualiza**
  `brain/wiki/index.md`. *(Log: parcial ✅. Index: ❌ nunca regenerado — gap.)*
- **R8.** `index.md` e `log.md` **não são páginas**: `log.md` já é excluído de
  `list_wiki_pages` e da reindexação; `index.md` deve seguir a mesma regra.
- **R9 (segurança, gap).** Caminhos vindos do cliente (`{path:path}`) devem
  ser resolvidos **dentro** de `brain/wiki/` — `../`, caminhos absolutos e
  symlinks escapando da raiz são rejeitados. Hoje não há nenhuma validação.
- **R10 (integridade, gap).** Escrita de página wiki deve ser **atômica**
  (arquivo temporário no mesmo diretório + `rename`), conforme PRD §2.
  Hoje é `write_text` direto: crash no meio corrompe a página.
- **R11.** Subpastas (`conceitos/`, `projetos/` do PRD §3.1) são permitidas
  na escrita (pai é criado automaticamente), mas `list_wiki_pages` hoje só
  varre o nível raiz (`glob("*.md")`) — listar recursivo é gap conhecido.

### 3.3 Busca
- **R12.** O filesystem (`brain/raw/` + `brain/wiki/`) é a **fonte da verdade**;
  o índice é derivado e reconstruível a qualquer momento (ADR 0001 §5).
  Arquivo novo/alterado entra, apagado sai, inalterado é pulado por hash —
  sincronizado a cada consulta e em `POST /search/reindex`.
- **R13.** Modos: `bm25`, `vector`, `hybrid` (default). `mode` inválido → `422`.
- **R14.** Híbrido = fusão **RRF** (k=60) do top-K lexical + top-K vetorial
  (peso vetorial 0.9), **um hit por documento** (melhor chunk). Guarda
  anti-contaminação já implementada: sem overlap lexical real com a query,
  retorna o ranking vetorial puro (achado do spike `fase2-real-corpus`:
  RRF cego degradou 0.917 → 0.605 de MRR).
- **R15.** Resposta de `/search` mantém o formato retrocompatível
  `{"raw": [...], "wiki": [...]}`; cada item: `source`, `path`, `snippet`,
  `matched_terms`, `score`. Sem `q` → listas vazias, HTTP 200.
- **R16.** Um embedder por índice (ADR 0001 §2): trocar o modelo apaga e
  reindexa tudo. **Proibido** misturar dimensões na mesma coluna/espaço.
  Prefixos `passage:`/`query:` do e5 fazem parte do contrato.
- **R17.** Testes e modo default usam `FakeEmbedder` determinístico
  (`EMBEDDER` ausente/`fake`): sem rede, sem download de modelo, sem banco.

### 3.4 Compilação por LLM (alvo — ainda não implementado, PRD RF02)
- **R18.** `compile(raw_id)` lê o item de `raw/` + `wiki/index.md` atual e
  pede ao LLM (via roteador `LLM_BASE_URL`/`LLM_API_KEY`/`LLM_MODEL`) que
  crie página nova ou atualize existente, com citação da fonte e
  `[[wikilinks]]`; persiste atomicamente, atualiza `index.md`, registra em
  `log.md` e marca o raw como `compiled: true`.
- **R19.** Falha do LLM ⇒ **nada é persistido** (nem página, nem flag) e o
  erro é propagado; o raw permanece compilável (idempotência por reexecução).
- **R20.** Nenhuma chamada de LLM fora do cliente único; nenhum provider
  hardcoded — só variáveis de ambiente.

### 3.5 Acesso MCP (alvo — ainda não implementado, PRD RF05)
- **R21.** Tools MCP são **adaptadores finos** sobre a mesma camada `core/`
  da API REST — nenhuma regra de negócio duplicada no servidor MCP.

---

## 4. Critérios de aceite

### 4.1 Já atendidos (baseline — não reabrir sem teste)
- [x] `POST /capture` salva arquivo com frontmatter e retorna `id`,
      `created_at`, `file_path`, `source`, `tags`; conteúdo vazio → `422`.
- [x] `GET /wiki` lista páginas + `index_content`; vazio → `pages: []`.
- [x] `GET /wiki/{path}` lê página; inexistente → `404`.
- [x] `PUT /wiki/{path}` cria/atualiza, escreve em disco e appenda em `log.md`.
- [x] `GET /search` case-insensitive, modos válidos, default `hybrid`,
      arquivo manual criado fora da API aparece sem duplicar, arquivo
      apagado some da busca seguinte.
- [x] `GET /health` expõe status + modelo/contagem do índice.
- [x] 51 testes verdes com embedder fake, sem rede nem modelo real.

### 4.2 Pendentes (a specar como tasks — ver `docs/architecture.md`)
- [ ] Dependências completas declaradas: `sentence-transformers` (para
      `EMBEDDER=sentence-transformer`), `openai`, `unidecode`; `.env.example`
      documenta `EMBEDDER` e `POSTGRES_*`.
- [ ] `id` de captura estável e único (UUID), sem sobrescrita em colisão.
- [ ] Escrita atômica (temp + rename) em captura e em página wiki.
- [ ] Proteção contra path traversal em `GET/PUT /wiki/{path}` (`../`, `/abs`).
- [ ] `ensure_dirs()` cria `brain/wiki/index.md` e `log.md` vazios se
      ausentes; `PUT /wiki` regenera `index.md` via `generate_index()`;
      `index.md` excluído de páginas e de busca.
- [ ] Testes isolados: hoje `setup_function` faz `rmtree` em `brain/raw` e
      `brain/wiki` **reais** — suíte deve rodar sobre diretório temporário.
- [ ] Busca lexical legada (`storage.search_brain`) removida ou delegando
      ao `SearchIndex` — uma única implementação de busca.
- [ ] `PUT /wiki` valida corpo com `WikiPageRequest` (hoje: `dict` livre).
- [ ] Compilação LLM (R18–R20) com mock nos testes + endpoint
      `POST /compile/{raw_id}`.
- [ ] Servidor MCP com as 6 tools do PRD delegando ao `core/`.
- [ ] pgvector atrás de `SearchIndex` **somente após**: corpus real do
      usuário ≥ 10–20 notas, re-medição no harness dos spikes e correção da
      degradação do híbrido (ADR 0001 §7; `spikes/fase2-real-corpus`).
- [ ] Primeiro commit + remote GitHub (hoje: zero commits, tudo untracked).

---

## 5. Edge cases conhecidos

| # | Caso | Comportamento exigido |
|---|---|---|
| E1 | Captura com `content` vazio/só espaços | `422` (validação Pydantic) |
| E2 | Duas capturas no mesmo segundo, mesmo slug | Segunda **não** sobrescreve a primeira (sufixo/UUID no nome ou erro explícito) |
| E3 | `GET /search` sem `q` ou `q=""` | `200` com `{"raw": [], "wiki": []}` |
| E4 | Query sem overlap lexical (só semântica) | Ranking vetorial puro, sem contaminação RRF (R14) |
| E5 | Query sem nenhum resultado | Listas vazias, `200` — nunca erro |
| E6 | Embedding falha ao capturar/escrever | Arquivo persiste; falha logada; próxima busca/reindexação corrige (R4) |
| E7 | Modelo de embedding trocado | Índice limpo e reindexação total (R16) |
| E8 | Arquivo editado/apagado manualmente em `brain/` | Próxima busca reflete (hash/`removed`) sem duplicar (R12) |
| E9 | `PUT /wiki/../../etc` ou path absoluto | Rejeitado (R9) — nunca escreve fora de `brain/wiki/` |
| E10 | Frontmatter YAML inválido num `.md` existente | Tratado como sem frontmatter; título cai para heading/stem; indexação não quebra |
| E11 | `brain/` inexistente no boot | `ensure_dirs()` cria `raw/` e `wiki/`; app sobe (lifespan) |
| E12 | LLM fora do ar / resposta inválida (compilação) | Nada persistido, raw segue não-compilado, erro propagado (R19) |
| E13 | Página wiki muito longa | Chunking por parágrafos com janela de 1200 chars; parágrafo gigante é fatiado |
| E14 | Acentos PT-BR na busca | Normalização NFKD sem diacríticos nos dois lados (query e corpus) |

---

## 6. Decisões e restrições herdadas (não renegociar aqui)

- **ADR 0001:** embedder canônico `intfloat/multilingual-e5-small` (384 dim,
  local); um modelo por índice; prefixos e5 obrigatórios; híbrido por RRF;
  filesystem = fonte da verdade; testes com `FakeEmbedder`.
- **Custo zero/portabilidade:** stack open-source, dados em Markdown legível
  (ObsidiAN/Git-friendly); banco é derivado, nunca fonte.
- **Sem evidência, sem pgvector:** spikes mediram ganho marginal do híbrido
  sobre BM25 em corpus sintético/derivado; promover Postgres exige corpus
  real (ver §4.2).

## 7. Riscos abertos para a revisão humana

1. **Ordem das frentes:** compilação LLM + MCP (promessa central do PRD) vs.
   endurecimento do MVP (segurança/integridade/testes) vs. pgvector.
   A arquitetura propõe: endurecer → compilar → MCP → pgvector condicional.
2. **README desatualizado:** não cita `search_index`, `/search/reindex`,
   `mode`, nem os gaps acima — corrigir junto da TASK-001.
3. **GitHub:** não há remote nem commits; publicar exige decisão do humano
   (nome/visibilidade do repositório).
