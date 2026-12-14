# PgVector (TASK-007) — bloqueio registrado

**Takeaway:** o código de `PgVectorSearchIndex` existe atrás da interface `SearchIndex`, mas **não é o default**. Falta corpus real (gatilho do `docs/architecture.md` §6).

## Gatilho (§6 do architecture.md)

Promover pgvector a default só quando **todos** valerem:
- (a) `brain/` com ≥ 10–20 notas reais do usuário;
- (b) re-medição no harness dos spikes com consultas reais;
- (c) critério do ADR 0001 §7 — híbrido com `MRR@10` ≥ baseline textual e `Hit@3 ≥ 0.8`.

## Estado atual (2026-12-13)

- **Corpus real:** `brain/raw/` vazio (0 notas). Bloqueio (a) não atendido.
- **Default continua** `InMemorySearchIndex` (com `FakeEmbedder` em testes).
- **Código adicionado:** `src/core/pgvector_index.py` — `PgVectorSearchIndex`
  atrás do Protocol `SearchIndex`, schema §3.3 (`vector(384)`, FTS `portuguese`,
  PK `(source_type, source_path)`), RRF k=60 peso 0.9 com guarda
  anti-contaminação. **Driver psycopg (v3) importado só neste módulo**
  (import preguiçoso em `_connect`/métodos); a suíte roda sem o banco.
- **Testes:** `tests/test_pgvector.py` cobre o contrato com um banco fake
  (sem rede), sem promover o pgvector a default.

## Como promover depois

Instalar o driver (`pip install psycopg`), subir o compose
(`docker-compose.yml` já sobe `pgvector/pgvector:pg16`), popular `brain/`
com notas reais, re-medir nos spikes e só então trocar o default.
