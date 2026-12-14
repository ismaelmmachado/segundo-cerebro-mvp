"""PgVectorSearchIndex — implementação do SearchIndex sobre Postgres+pgvector.

O driver psycopg (v3) é importado apenas dentro de `_connect`:
psycopg vive só neste módulo (TASK-007).

Schema (docs/architecture.md §3.3):
- documents: uma linha por documento (raw/wiki), PK (source_type, source_path)
- chunks: uma linha por chunk, embedding vector(384) e fts tsvector (PT-BR)
"""

from typing import Dict, List, Optional, Tuple

from .search_index import (
    SearchHit,
    SearchIndex,
    _tokens,
    chunk_text,
    document_hash,
)

# ---------------------------------------------------------------------------
# Schema (docs/architecture.md §3.3)
# ---------------------------------------------------------------------------

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    source_type text CHECK (source_type IN ('raw', 'wiki')),
    source_path text,
    title text,
    tags text[],
    doc_hash text,
    embedding_model text,
    updated_at timestamptz,
    PRIMARY KEY (source_type, source_path)
);

CREATE TABLE IF NOT EXISTS chunks (
    source_type text,
    source_path text,
    chunk_index int,
    text text,
    embedding vector(384),
    embedding_model text,
    fts tsvector,
    PRIMARY KEY (source_type, source_path, chunk_index),
    FOREIGN KEY (source_type, source_path)
        REFERENCES documents(source_type, source_path) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS chunks_fts_idx ON chunks USING GIN (fts);
"""

# ---------------------------------------------------------------------------
# Fusão RRF (mesma fórmula da InMemorySearchIndex, k=60, peso vetorial 0.9)
# ---------------------------------------------------------------------------

RRF_K = 60
VECTOR_WEIGHT = 0.9


def rrf_fuse(query: str, lexical: List[dict], vector: List[dict], limit: int = 10) -> List[dict]:
    """Funde rankings lexical (FTS/BM25) e vetorial (cosine) por RRF.

    - `lexical`/`vector` são listas de dicts com chaves:
      `key` = (source_type, source_path), `text`, `score`.
    - Um hit por documento (melhor chunk).
    - Guarda anti-contaminação: sem overlap lexical real com a query,
      retorna só o ranking vetorial (mesmo critério da spec R14).
    """
    query_terms = set(_tokens(query))

    lexical_overlap = any(query_terms & set(_tokens(item["text"])) for item in lexical)
    if not lexical_overlap:
        pool = list(vector)
    else:
        scores: Dict[Tuple[str, str], float] = {}
        best_chunk: Dict[Tuple[str, str], dict] = {}

        for pos, item in enumerate(lexical, start=1):
            key = item["key"]
            scores[key] = scores.get(key, 0.0) + 1.0 / (RRF_K + pos)
            if key not in best_chunk or item["score"] > best_chunk[key]["score"]:
                best_chunk[key] = item
        for pos, item in enumerate(vector, start=1):
            key = item["key"]
            scores[key] = scores.get(key, 0.0) + VECTOR_WEIGHT * (1.0 / (RRF_K + pos))
            if key not in best_chunk or item["score"] > best_chunk[key]["score"]:
                best_chunk[key] = item

        pool = [
            {"key": key, "text": best_chunk[key]["text"], "score": score}
            for key, score in scores.items()
        ]

    # Um hit por documento, na ordem do score.
    best_by_key: Dict[Tuple[str, str], dict] = {}
    for item in pool:
        key = item["key"]
        current = best_by_key.get(key)
        if current is None or item["score"] > current["score"]:
            best_by_key[key] = item
    ordered = sorted(best_by_key.values(), key=lambda item: -item["score"])[:limit]
    return ordered


# ---------------------------------------------------------------------------
# Índice sobre Postgres+pgvector
# ---------------------------------------------------------------------------

class PgVectorSearchIndex:
    """Implementação de SearchIndex sobre Postgres+pgvector.

    - Um embedder por índice (ADR 0001): troca de modelo = reindexar tudo.
    - Driver psycopg (v3) é importado apenas em `_connect`.
    """

    def __init__(self, embedder, dsn: Optional[str] = None):
        self.embedder = embedder
        self.embedding_model = embedder.model_name
        self._dsn = dsn

    # -- conexão (psycopg só vive aqui) ------------------------------------

    def _connect(self):
        import psycopg  # driver psycopg (v3)

        if self._dsn is None:
            from . import config

            self._dsn = config.get_postgres_dsn()
        return psycopg.connect(dsn=self._dsn)

    def _run(self, sql: str, params=None, fetch: str = "all"):
        """Executa SQL e devolve fetchall/fetchone/none."""
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                if fetch == "one":
                    return cur.fetchone()
                if fetch == "none":
                    return None
                return cur.fetchall()
        finally:
            conn.close()

    def create_schema(self) -> None:
        """Cria as tabelas documents/chunks se não existirem."""
        sql = "; ".join(part.strip() for part in SCHEMA_SQL.split(";") if part.strip())
        self._run(sql, fetch="none")

    # -- escrita -----------------------------------------------------------

    def index_document(
        self,
        source_type: str,
        source_path: str,
        title: str,
        content: str,
        tags: Optional[List[str]] = None,
    ) -> dict:
        tags = tags or []
        doc_hash = document_hash(title, content, tags)

        existing = self._run(
            "SELECT doc_hash FROM documents WHERE source_type = %s AND source_path = %s",
            (source_type, source_path),
            fetch="one",
        )
        if existing is not None and existing[0] == doc_hash:
            return {"indexed": False, "skipped": True, "chunks": 0}

        body = f"{title}\n\n{content}".strip()
        texts = chunk_text(body)
        vectors = self.embedder.embed_documents(texts)

        self._run(
            """
            INSERT INTO documents
                (source_type, source_path, title, tags, doc_hash, embedding_model, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (source_type, source_path) DO UPDATE
            SET title = EXCLUDED.title, tags = EXCLUDED.tags,
                doc_hash = EXCLUDED.doc_hash, updated_at = now()
            """,
            (source_type, source_path, title, tags, doc_hash, self.embedding_model),
            fetch="none",
        )
        for i, (text, vector) in enumerate(zip(texts, vectors)):
            self._run(
                """
                INSERT INTO chunks
                    (source_type, source_path, chunk_index, text, embedding, embedding_model, fts)
                VALUES (%s, %s, %s, %s, %s::vector, %s, to_tsvector('portuguese', %s))
                ON CONFLICT (source_type, source_path, chunk_index) DO UPDATE
                SET text = EXCLUDED.text, embedding = EXCLUDED.embedding
                """,
                (source_type, source_path, i, text, vector, self.embedding_model, text),
                fetch="none",
            )
        return {"indexed": True, "skipped": False, "chunks": len(texts)}

    def remove_document(self, source_type: str, source_path: str) -> bool:
        exists = self._run(
            "SELECT 1 FROM documents WHERE source_type = %s AND source_path = %s",
            (source_type, source_path),
            fetch="one",
        )
        if exists is None:
            return False
        self._run(
            "DELETE FROM documents WHERE source_type = %s AND source_path = %s",
            (source_type, source_path),
            fetch="none",
        )
        return True

    # -- protocol ----------------------------------------------------------

    @property
    def document_count(self) -> int:
        rows = self._run("SELECT count(*) FROM documents", fetch="all")
        return int(rows[0][0]) if rows else 0

    def search(self, query: str, mode: str = "hybrid", limit: int = 10) -> List[SearchHit]:
        if mode not in ("bm25", "vector", "hybrid"):
            raise ValueError(f"mode inválido: {mode!r} (use bm25, vector, hybrid)")

        lexical: List[dict] = []
        rows = self._run(
            """
            SELECT source_type, source_path, chunk_index, text
            FROM chunks
            WHERE fts @@ plainto_tsquery('portuguese', %s)
            ORDER BY ts_rank(fts, plainto_tsquery('portuguese', %s)) DESC
            """,
            (query, query),
        )
        for row in rows:
            lexical.append({"key": (row[0], row[1]), "text": row[3], "score": 1.0})

        vector = self._vector_ranking(query, limit)

        merged = rrf_fuse(query, lexical, vector, limit)

        hits: List[SearchHit] = []
        seen = set()
        for item in merged:
            key = item["key"]
            if key in seen:
                continue
            seen.add(key)
            hits.append(
                SearchHit(
                    source_type=key[0],
                    source_path=key[1],
                    title=key[1],
                    snippet=item["text"][:140],
                    matched_terms=sorted(set(_tokens(query)) & set(_tokens(item["text"]))),
                    score=item["score"],
                )
            )
        return hits[:limit]

    def _vector_ranking(self, query: str, limit: int) -> List[dict]:
        qv = self.embedder.embed_query(query)
        rows = self._run(
            """
            SELECT source_type, source_path, chunk_index, text
            FROM chunks
            ORDER BY embedding <=> %s
            LIMIT %s
            """,
            (qv, limit),
        )
        return [{"key": (row[0], row[1]), "text": row[3], "score": 1.0} for row in rows]
