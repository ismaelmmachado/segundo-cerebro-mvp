# ADR 0001 — Embedder canônico e índice reconstruível (Fase 2)

**Status:** aceito (com base no spike `spikes/fase2-embedding-eval/`)

## Contexto

A decisão inicial da Fase 2 era `nomic-embed-text` via Ollama (768 dim) com
fallback `all-MiniLM-L6-v2` (384 dim) na mesma coluna — vetores de dimensões
e espaços diferentes misturados, o que é inválido. Não há Ollama nem Docker
no ambiente de desenvolvimento, e o corpus é predominantemente em português.

## Evidência (spike, CPU, corpus sintético PT-BR: 15 notas, 14 consultas)

| Sistema | dim | MRR@10 | Hit@3 |
|---|---|---|---|
| BM25 (baseline sem modelo) | — | 0.952 | 1.000 |
| `all-MiniLM-L6-v2` (monolíngue EN) | 384 | 0.750 | 0.929 |
| `multilingual-e5-small` | 384 | 1.000 | 1.000 |
| `BAAI/bge-m3` | 1024 | 1.000 | 1.000 |

O corpus é fácil demais para declarar um vencedor absoluto; o sinal robusto
é a **falha do monolíngue em inglês em português**, inclusive no híbrido.

## Decisão

1. **Embedder canônico: `intfloat/multilingual-e5-small`** (384 dim, local via
   sentence-transformers). `nomic-embed-text` vira *challenger*: só o
   substitui se vencer no mesmo harness com notas reais.
2. **Um modelo por índice.** Trocar o embedder apaga e reindexa tudo; cada
   chunk guarda `embedding_model`. Misturar dimensões na mesma coluna é proibido.
3. **Prefixos do e5 fazem parte do contrato** (`passage:`/`query:`).
4. **Híbrido = top-K lexical + top-K vetorial, fusão por RRF** (nada de
   "50% + 50%" sobre scores de escalas incompatíveis).
5. **Filesystem é a fonte da verdade.** O índice (memória ou pgvector) é um
   derivado reconstruível: chunking por parágrafos, `content_hash` SHA-256 e
   reindexação idempotente a partir de `brain/`.
6. **Testes usam `FakeEmbedder` determinístico** — nunca modelo real/Ollama.
7. **Critério de aceite:** com 10–20 notas *reais* do usuário, o híbrido deve
   ter MRR@10 ≥ baseline textual e Hit@3 ≥ 0.8; empatando, entrega-se a
   infraestrutura + FTS melhorado, sem ganho semântico fingido.

## Consequências

- PostgreSQL/pgvector entra atrás da interface `SearchIndex` quando houver
  Docker disponível; até lá, `InMemorySearchIndex` é a implementação.
- `docker-compose.yml` sobe **só o banco** em desenvolvimento.
- O embedder real fica atrás de `EMBEDDER=sentence-transformer` (default:
  fake), para a aplicação subir sem download de modelo.
