"""Testes de integração para src/api/main.py — endpoints FastAPI do MVP."""

import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Base do projeto
PROJECT_ROOT = Path(__file__).resolve().parent.parent

import sys
src_path = str(PROJECT_ROOT / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from src.api.main import app

client = TestClient(app)


def setup_function():
    """Limpar brain/ entre testes de API."""
    for d in ["brain/raw", "brain/wiki"]:
        path = PROJECT_ROOT / d
        if path.exists():
            shutil.rmtree(str(path))
        path.mkdir(parents=True, exist_ok=True)


def test_health():
    """GET /health deve retornar status OK."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_capture_note_endpoint():
    """POST /capture deve salvar nota e retornar metadata."""
    response = client.post(
        "/capture",
        json={
            "content": "Conteúdo de teste via API",
            "title": "Nota API",
            "tags": ["api", "test"],
        },
    )
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()
    assert "id" in data
    assert "created_at" in data
    assert "file_path" in data
    assert data["tags"] == ["api", "test"]
    assert data["file_path"].endswith(".md")

    raw_dir = PROJECT_ROOT / "brain" / "raw"
    files = [f for f in os.listdir(str(raw_dir)) if f.endswith(".md")]
    assert len(files) == 1


def test_wiki_index_empty():
    """GET /wiki quando wiki/ vazio deve retornar lista vazia."""
    response = client.get("/wiki")
    assert response.status_code == 200
    data = response.json()
    assert "pages" in data
    assert data["pages"] == []


def test_wiki_read_page():
    """GET /wiki/{path} deve ler página existente."""
    wiki_dir = PROJECT_ROOT / "brain" / "wiki"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    (wiki_dir / "minha-pagina.md").write_text(
        "# Minha Página\n\nConteúdo.", encoding="utf-8"
    )

    response = client.get("/wiki/minha-pagina.md")
    assert response.status_code == 200
    data = response.json()
    assert data["path"] == "minha-pagina.md"
    assert "# Minha Página" in data["content"]


def test_wiki_read_page_not_found():
    """GET /wiki/{path} para página inexistente deve retornar 404."""
    response = client.get("/wiki/nao-existe.md")
    assert response.status_code == 404


def test_wiki_update_page():
    """PUT /wiki/{path} deve criar/atualizar página e retornar conteúdo."""
    response = client.put(
        "/wiki/nova-pagina.md",
        json={"content": "# Nova Página\n\nConteúdo inicial.", "summary": "Criando página nova"},
    )
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()
    assert "# Nova Página" in data["content"]

    wiki_file = PROJECT_ROOT / "brain" / "wiki" / "nova-pagina.md"
    assert wiki_file.exists()
    file_content = wiki_file.read_text(encoding="utf-8")
    assert "# Nova Página" in file_content


def test_search_result_has_score():
    """SearchResult deve carregar o score do ranking (RRF)."""
    from src.models import SearchResult

    result = SearchResult(source="raw", path="a.md", snippet="s", matched_terms=[])
    assert result.score == 0.0


def test_search_rejects_invalid_mode():
    """GET /search com mode inválido deve retornar 422."""
    response = client.get("/search", params={"q": "x", "mode": "magico"})
    assert response.status_code == 422


def test_search_accepts_modes_and_defaults_to_hybrid():
    """GET /search deve aceitar mode=bm25|vector|hybrid (default hybrid)."""
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "nota-modo.md").write_text(
        "---\n---\nConteúdo sobre PostgreSQL e pgvector.\n", encoding="utf-8"
    )

    for params in (
        {"q": "postgresql"},
        {"q": "postgresql", "mode": "bm25"},
        {"q": "postgresql", "mode": "vector"},
        {"q": "postgresql", "mode": "hybrid"},
    ):
        response = client.get("/search", params=params)
        assert response.status_code == 200, params
        data = response.json()
        assert "raw" in data and "wiki" in data


def test_search_endpoint():
    """GET /search?q= deve buscar em raw e wiki."""
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "2026-01-01_test.md").write_text(
        "---\nid: t1\n---\nConteúdo sobre postgresql.", encoding="utf-8"
    )

    response = client.get("/search?q=postgresql")
    assert response.status_code == 200
    data = response.json()
    assert "raw" in data
    assert "wiki" in data
    assert len(data["raw"]) >= 1


def test_search_finds_manual_file_alongside_indexed_one_without_duplicates():
    """Arquivo criado fora da API deve aparecer junto de um já indexado, sem duplicar."""
    capture = client.post(
        "/capture",
        json={"content": "Conteúdo indexado sobre PostgreSQL.", "title": "Indexado", "tags": []},
    )
    assert capture.status_code == 200

    raw_dir = PROJECT_ROOT / "brain" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "manual-misto.md").write_text(
        "---\n---\nConteúdo manual sobre PostgreSQL.\n", encoding="utf-8"
    )

    response = client.get("/search", params={"q": "postgresql", "mode": "hybrid"})
    assert response.status_code == 200
    paths = [r["path"] for r in response.json()["raw"]]
    assert "manual-misto.md" in paths
    assert paths.count("manual-misto.md") == 1


def test_search_omits_deleted_file():
    """Arquivo apagado de brain/ deve sumir da busca na consulta seguinte."""
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / "apagavel.md"
    target.write_text("---\n---\nConteúdo único sobre zepelimterms.\n", encoding="utf-8")
    try:
        found = client.get("/search", params={"q": "zepelimterms"})
        assert any(r["path"] == "apagavel.md" for r in found.json()["raw"])

        target.unlink()
        gone = client.get("/search", params={"q": "zepelimterms"})
        assert all(r["path"] != "apagavel.md" for r in gone.json()["raw"])
    finally:
        target.unlink(missing_ok=True)


def test_search_case_insensitive():
    """GET /search deve ser case-insensitive."""
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "test.md").write_text(
        "---\n---\nConteúdo sobre PostgreSQL.", encoding="utf-8"
    )

    response = client.get("/search?q=postgresql")  # lowercase
    assert response.status_code == 200
    data = response.json()
    assert len(data["raw"]) >= 1
