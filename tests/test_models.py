"""Testes para src/models.py — schemas Pydantic v2 do Segundo Cérebro MVP."""

from pydantic import ValidationError
import pytest

from src.models import (
    CaptureRequest,
    CaptureResponse,
    WikiPage,
    WikiIndex,
    SearchResult,
    SourceEnum,
)


def test_capture_request_minimal():
    """CaptureRequest deve funcionar com apenas content."""
    req = CaptureRequest(content="Minha nota aqui")
    assert req.content == "Minha nota aqui"
    assert req.title == ""
    assert req.tags == []


def test_capture_request_full():
    """CaptureRequest deve aceitar título e tags."""
    req = CaptureRequest(content="Ideia", title="Minha Ideia", tags=["design", "urgente"])
    assert req.content == "Ideia"
    assert req.title == "Minha Ideia"
    assert req.tags == ["design", "urgente"]


def test_capture_request_empty_content_invalid():
    """CaptureRequest não deve aceitar content vazio."""
    with pytest.raises(ValidationError):
        CaptureRequest(content="")


def test_capture_response():
    """CaptureResponse deve ter todos os campos esperados."""
    resp = CaptureResponse(
        id="abc123",
        created_at="2026-12-11T08:00:00+00:00",
        file_path="brain/raw/2026-12-11_080000_minha-nota.md",
        source="capture",
        tags=["design"],
    )
    assert resp.id == "abc123"
    assert resp.source == "capture"


def test_wiki_page():
    """WikiPage deve conter path, content e metadata."""
    page = WikiPage(
        path="conceitos.md",
        content="# Conceitos",
        metadata={"created_at": "2026-12-11T08:00:00+00:00"},
    )
    assert page.path == "conceitos.md"
    assert page.content == "# Conceitos"


def test_wiki_index():
    """WikiIndex deve conter lista de páginas e conteúdo do index.md."""
    index = WikiIndex(
        pages=[{"path": "a.md", "title": "A"}],
        index_content="# Índice",
    )
    assert len(index.pages) == 1
    assert index.index_content == "# Índice"


def test_search_result():
    """SearchResult deve conter source, path, snippet e matched_terms."""
    result = SearchResult(
        source="raw",
        path="nota.md",
        snippet="...conteúdo encontrado...",
        matched_terms=["postgresql"],
    )
    assert result.source == "raw"
    assert "postgresql" in result.matched_terms


def test_search_result_valid_sources():
    """SearchResult.source deve ser 'raw' ou 'wiki'."""
    SearchResult(source="raw", path="a.md", snippet="", matched_terms=[])
    SearchResult(source="wiki", path="b.md", snippet="", matched_terms=[])
    with pytest.raises(ValidationError):
        SearchResult(source="invalido", path="c.md", snippet="", matched_terms=[])
