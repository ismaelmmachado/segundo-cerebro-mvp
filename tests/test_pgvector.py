"""Testes do PgVectorSearchIndex (TASK-007) — sem banco, sem rede.

O contrato do índice é testado com fakes: schema, RRF com guarda
anti-contaminação e o protocolo `SearchIndex`. O driver psycopg
nunca é importado aqui.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
src_path = str(PROJECT_ROOT / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from src.core.search_index import FakeEmbedder
from src.core.pgvector_index import SCHEMA_SQL, PgVectorSearchIndex, rrf_fuse


def test_schema_has_documents_and_chunks_with_vector_384():
    """Schema §3.3: documents + chunks com embedding vector(384) e FTS."""
    assert "documents" in SCHEMA_SQL
    assert "chunks" in SCHEMA_SQL
    assert "vector(384)" in SCHEMA_SQL
    assert "tsvector" in SCHEMA_SQL
    assert "(source_type, source_path)" in SCHEMA_SQL


def test_pgvector_implements_search_index_protocol():
    """PgVectorSearchIndex satisfaz o Protocol SearchIndex."""
    index = PgVectorSearchIndex(FakeEmbedder(dimension=64))
    assert hasattr(index, "search")
    assert hasattr(index, "index_document")
    assert hasattr(index, "remove_document")
    assert index.embedding_model == "fake-embedder"


def test_rrf_fuses_lexical_and_vector():
    """RRF funde um ranking lexical e um vetorial, um hit por documento."""
    fused = rrf_fuse(
        "banco de dados",
        lexical=[{"key": ("raw", "a.md"), "text": "banco de dados sql", "score": 1.0}],
        vector=[{"key": ("wiki", "b.md"), "text": "receita de bolo", "score": 1.0}],
        limit=10,
    )
    keys = [item["key"] for item in fused]
    assert keys, "RRF deve retornar ao menos um documento"
    # Um item por documento
    assert len(keys) == len(set(keys))


def test_rrf_guard_without_lexical_overlap_returns_vector_pure():
    """R14: sem overlap lexical real, retorna o ranking vetorial puro."""
    vector = [
        {"key": ("raw", "a.md"), "text": "gatos e cachorros", "score": 1.0},
        {"key": ("raw", "b.md"), "text": "outra coisa", "score": 0.5},
    ]
    fused = rrf_fuse("significado profundo oculto", lexical=[], vector=vector, limit=10)
    assert [item["key"] for item in fused] == [("raw", "a.md"), ("raw", "b.md")]


def test_search_index_has_no_postgres_driver_imports():
    """Driver psycopg só vive no módulo pgvector (TASK-007)."""
    source = (PROJECT_ROOT / "src/core/search_index.py").read_text(encoding="utf-8")
    assert "psycopg" not in source
    assert "psycopg2" not in source


def test_pgvector_module_imports_without_psycopg():
    """Import do módulo não requer o driver (import preguiçoso)."""
    import subprocess
    import sys

    code = (
        "import sys; sys.path.insert(0, {src!r}); "
        "import src.core.pgvector_index; "
        "print('psycopg' in sys.modules)"
    ).format(src=str(PROJECT_ROOT / "src"))
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "False"
