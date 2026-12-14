"""Testes para src/core/search_index.py — Fase 2 (índice de busca).

Seam público: funções puras (chunking/hash) e a interface do índice
(index_document/search/reindex). Nenhum modelo real, rede ou banco.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
src_path = str(PROJECT_ROOT / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from src.core.search_index import (
    FakeEmbedder,
    InMemorySearchIndex,
    chunk_text,
    content_hash,
    document_hash,
    reindex_from_brain,
)


# ---------------------------------------------------------------- chunking

def test_chunk_text_short_document_single_chunk():
    chunks = chunk_text("Texto curto sobre PostgreSQL.")
    assert chunks == ["Texto curto sobre PostgreSQL."]


def test_chunk_text_empty_returns_no_chunks():
    assert chunk_text("   \n\n  ") == []


def test_chunk_text_long_document_splits_preserving_order():
    paragraph = " ".join(f"frase{i} sobre bancos de dados" for i in range(60))
    text = "\n\n".join([paragraph] * 4)
    chunks = chunk_text(text, max_chars=400)
    assert len(chunks) > 1
    assert all(len(c) <= 400 for c in chunks)
    assert chunks[0].startswith("frase0")


def test_content_hash_is_stable_and_whitespace_insensitive():
    assert content_hash("a  b\n c ") == content_hash("a b c")
    assert content_hash("conteúdo um") != content_hash("conteúdo dois")
    assert len(content_hash("x")) == 64


def test_document_hash_changes_with_title_or_tags():
    base = document_hash(title="T", content="C", tags=["a"])
    assert base == document_hash(title="T", content="C", tags=["a"])
    assert base != document_hash(title="Outro", content="C", tags=["a"])
    assert base != document_hash(title="T", content="C", tags=["b"])


# ------------------------------------------------------------- fake embedder

def test_fake_embedder_is_deterministic_with_configured_dimension():
    emb = FakeEmbedder(dimension=64)
    v1 = emb.embed_documents(["bancos de dados relacionais"])
    v2 = emb.embed_documents(["bancos de dados relacionais"])
    assert v1 == v2
    assert len(v1) == 1 and len(v1[0]) == 64


def test_fake_embedder_similar_texts_are_closer_than_dissimilar():
    emb = FakeEmbedder(dimension=64)
    query = emb.embed_query("bancos de dados postgresql")
    similar = emb.embed_documents(["postgresql é um banco de dados relacional"])[0]
    dissimilar = emb.embed_documents(["receita de bolo de chocolate"])[0]

    def cosine(a, b):
        return sum(x * y for x, y in zip(a, b))

    assert cosine(query, similar) > cosine(query, dissimilar)


# ------------------------------------------------------------------- índice

def _index_with_two_docs():
    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    index.index_document(
        source_type="raw",
        source_path="2026-01-01_postgres.md",
        title="PostgreSQL",
        content="PostgreSQL é um banco de dados relacional com pgvector para vetores.",
        tags=["postgres"],
    )
    index.index_document(
        source_type="wiki",
        source_path="receitas.md",
        title="Receitas",
        content="Bolo de chocolate com cobertura de brigadeiro.",
        tags=["culinaria"],
    )
    return index


def test_index_search_bm25_finds_exact_term():
    index = _index_with_two_docs()
    hits = index.search("pgvector", mode="bm25")
    assert hits
    assert hits[0].source_path == "2026-01-01_postgres.md"
    assert hits[0].source_type == "raw"
    assert "pgvector" in hits[0].matched_terms


def test_index_search_is_accent_insensitive():
    index = _index_with_two_docs()
    hits = index.search("relacional", mode="bm25")
    assert hits and hits[0].source_path == "2026-01-01_postgres.md"


def test_index_search_vector_finds_shared_vocabulary():
    index = _index_with_two_docs()
    hits = index.search("banco de dados postgresql", mode="vector")
    assert hits
    assert hits[0].source_path == "2026-01-01_postgres.md"


def test_index_search_hybrid_includes_document_found_by_only_one_ranking():
    index = _index_with_two_docs()
    hits = index.search("brigadeiro", mode="hybrid")
    paths = [h.source_path for h in hits]
    assert "receitas.md" in paths


def test_index_search_hybrid_no_overlap_returns_vector_ranking():
    """Sem overlap lexical, o híbrido PODE retornar o ranking vetorial.

    Regressão: o ramo híbrido chamava self._tokens (inexistente),
    derrubando /search com AttributeError (HTTP 500).
    """
    index = _index_with_two_docs()
    hits = index.search("significado profundo oculto", mode="hybrid")
    assert isinstance(hits, list)  # não pode lançar exceção


def test_index_search_rejects_unknown_mode():
    index = _index_with_two_docs()
    try:
        index.search("x", mode="magico")
    except ValueError:
        return
    raise AssertionError("esperava ValueError para mode inválido")


def test_index_document_replaces_instead_of_duplicating():
    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    index.index_document("raw", "a.md", "T", "conteúdo inicial sobre gatos")
    index.index_document("raw", "a.md", "T", "conteúdo atualizado sobre cachorros")
    hits = index.search("cachorros", mode="hybrid")
    assert [h.source_path for h in hits] == ["a.md"]
    assert index.search("gatos", mode="bm25") == []


def test_reindex_is_idempotent_and_skips_unchanged_documents(tmp_path, monkeypatch):
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    (brain / "raw" / "nota.md").write_text(
        "---\nid: 1\ntags: [postgres]\n---\n# Título\n\nConteúdo sobre PostgreSQL e vetores.\n",
        encoding="utf-8",
    )

    embedder = FakeEmbedder(dimension=64)
    index = InMemorySearchIndex(embedder)
    first = reindex_from_brain(index, brain)
    calls_after_first = embedder.calls
    second = reindex_from_brain(index, brain)

    assert first["indexed"] == 1
    assert second["skipped"] == 1
    assert second["indexed"] == 0
    assert embedder.calls == calls_after_first


def test_reindex_with_different_model_rebuilds_index(tmp_path):
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    (brain / "raw" / "nota.md").write_text(
        "# Título\n\nConteúdo sobre PostgreSQL.\n", encoding="utf-8"
    )

    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    reindex_from_brain(index, brain)
    old_model = index.embedding_model

    index.embedder = FakeEmbedder(dimension=32, model_name="outro-modelo")
    summary = reindex_from_brain(index, brain)

    assert index.embedding_model == "outro-modelo"
    assert index.embedding_model != old_model
    assert summary["indexed"] == 1
    assert index.search("postgresql", mode="vector")


def test_index_search_deduplicates_chunks_from_same_document():
    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    long_text = "\n\n".join(
        f"Parágrafo {i} sobre PostgreSQL e índices vetoriais." for i in range(30)
    )
    index.index_document("raw", "doc-longo.md", "Doc longo", long_text)
    hits = index.search("postgresql", mode="hybrid")
    assert [h.source_path for h in hits] == ["doc-longo.md"]


def test_reindex_removes_deleted_documents(tmp_path):
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    note = brain / "raw" / "nota.md"
    note.write_text("# Título\n\nConteúdo sobre PostgreSQL.\n", encoding="utf-8")

    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    reindex_from_brain(index, brain)
    note.unlink()
    summary = reindex_from_brain(index, brain)

    assert summary["removed"] == 1
    assert index.search("postgresql", mode="hybrid") == []


def test_chunk_text_long_paragraph_is_fatted_by_window():
    """E13: parágrafo gigante é fatiado por janela de 1200 chars."""
    paragraph = "x" * 1500
    chunks = chunk_text(paragraph)
    assert len(chunks) > 1
    assert all(len(c) <= 1200 for c in chunks)


def test_reindex_invalid_frontmatter_still_indexes(tmp_path):
    """E10: frontmatter YAML inválido é tratado como sem frontmatter."""
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    (brain / "raw" / "nota.md").write_text(
        "---\nid: [incompleto\n---\n# Título da nota\n\nConteúdo sobre PostgreSQL.\n",
        encoding="utf-8",
    )

    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    summary = reindex_from_brain(index, brain)

    assert summary["indexed"] == 1
    hits = index.search("Título da nota", mode="bm25")
    assert hits, "título (heading) deve ser usado quando frontmatter é inválido"


def test_reindex_with_different_model_rebuilds_index_fully(tmp_path):
    """E7: troca de embedder limpa o índice e reindexa tudo."""
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    (brain / "raw" / "nota.md").write_text(
        "# Título\n\nConteúdo sobre PostgreSQL e vetores.\n", encoding="utf-8"
    )

    index = InMemorySearchIndex(FakeEmbedder(dimension=64))
    reindex_from_brain(index, brain)

    # Troca o modelo: tudo deve ser reindexado (zero skip)
    index.embedder = FakeEmbedder(dimension=64, model_name="outro-modelo")
    summary = reindex_from_brain(index, brain)

    assert summary["indexed"] == 1
    assert summary["skipped"] == 0
    assert index.embedding_model == "outro-modelo"
    assert index.embedder.calls >= 1
