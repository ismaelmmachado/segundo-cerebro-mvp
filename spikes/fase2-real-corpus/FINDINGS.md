# Avaliação com corpus real do repo — Fase 2

**Pergunta:** o híbrido (BM25 + vetor, RRF) supera o BM25 com
`multilingual-e5-small` usando o código de produção
(`InMemorySearchIndex` + `SentenceTransformerEmbedder`)?
**Corpus:** 12 documentos em `brain/wiki/` derivados de `docs/PRD.MD`
(único texto substantivo do repo) — **não são notas do usuário**.
**Consultas:** 12 parafraseadas + 8 sem overlap lexical intencional.
Reproduzível: `python spikes/fase2-real-corpus/eval_real.py`
(resultados em `results-real.json`).

## Medido

| Cenário | BM25 | Vetor | Híbrido RRF |
|---|---|---|---|
| 12 consultas parafraseadas | 0.917 / 0.917 | 0.944 / 1.000 | 0.944 / 1.000 |
| 8 consultas sem overlap lexical | 0.320 / 0.250 | **0.917 / 1.000** | 0.605 / 0.750 |

(MRR@10 / Hit@3, e5-small 384 dim, carga do modelo ~7s em CPU)

## Leitura

1. **Critério formal atendido por margem fina** nas consultas comuns
   (+0.027 de MRR sobre o BM25) — insuficiente para declarar vitória.
2. **Achado real:** onde o lexical falha, a fusão RRF cega **piora** o
   vetor puro (0.917 → 0.605). Ranking ruim contamina o híbrido;
   "hybrid por default" precisa de guarda (ex.: fundir só acima de
   limiar de score, ou ponderar pela confiança de cada ranking).
3. `brain/` tinha apenas placeholders de teste (23–28 bytes). Sem notas
   reais do usuário, **não há evidência para promover PostgreSQL/pgvector**:
   a decisão do ADR 0001 permanece — índice em memória atrás de
   `SearchIndex`, pgvector quando houver corpus e Docker reais.

## Decisão

- Manter `InMemorySearchIndex` como implementação da Fase 2.
- Não promover pgvector.)
- Antes de qualquer promoção: (a) popular `brain/` com notas reais do
  usuário; (b) re-medir com consultas suas; (c) resolver a degradação
  do híbrido em consultas sem overlap.
