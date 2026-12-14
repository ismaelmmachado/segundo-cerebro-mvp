"""Testes de integração para src/api/main.py — isolados em tmp_path (TASK-004)."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
src_path = str(PROJECT_ROOT / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from src.api.main import app
from src.core.search_index import InMemorySearchIndex, FakeEmbedder


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Client com BRAIN_DIR temporário: suíte nunca toca no brain/ real."""
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    monkeypatch.setenv("BRAIN_DIR", str(brain))
    # Reset do índice compartilhado para cada teste
    import src.api.main as main_module
    main_module.search_index = InMemorySearchIndex(FakeEmbedder())
    return TestClient(app), brain


def test_health(client):
    """GET /health deve retornar status OK."""
    c, _ = client
    response = c.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_capture_note_endpoint(client):
    """POST /capture salva nota e retorna metadata."""
    c, brain = client
    response = c.post(
        "/capture",
        json={"content": "Conteúdo de teste via API", "title": "Nota API", "tags": ["api", "test"]},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["id"] and data["tags"] == ["api", "test"]
    assert data["file_path"].endswith(".md")
    files = [f for f in (brain / "raw").iterdir() if f.suffix == ".md"]
    assert len(files) == 1


def test_capture_content_empty_rejected(client):
    """E1: content vazio ou só espaços -> 422."""
    c, _ = client
    r = c.post("/capture", json={"content": "   ", "title": "x"})
    assert r.status_code == 422
    r2 = c.post("/capture", json={"content": ""})
    assert r2.status_code == 422


def test_wiki_index_empty(client):
    """GET /wiki quando wiki/ vazio retorna lista vazia."""
    c, _ = client
    response = c.get("/wiki")
    assert response.status_code == 200
    assert response.json()["pages"] == []


def test_wiki_read_page(client):
    """GET /wiki/{path} lê página existente."""
    c, brain = client
    wiki_dir = brain / "wiki"
    wiki_dir.mkdir(parents=True, exist_ok=True)
    (wiki_dir / "minha-pagina.md").write_text("# Minha Página\n\nConteúdo.", encoding="utf-8")

    response = c.get("/wiki/minha-pagina.md")
    assert response.status_code == 200
    assert "# Minha Página" in response.json()["content"]


def test_wiki_read_page_not_found(client):
    """GET /wiki/{path} inexistente -> 404."""
    c, _ = client
    assert c.get("/wiki/nao-existe.md").status_code == 404


def test_wiki_update_page(client):
    """PUT /wiki/{path} cria/atualiza página e regenera index.md."""
    c, brain = client
    response = c.put(
        "/wiki/nova-pagina.md",
        json={"content": "# Nova Página\n\nConteúdo inicial.", "summary": "Criando página nova"},
    )
    assert response.status_code == 200, response.text
    assert "# Nova Página" in response.json()["content"]
    assert (brain / "wiki" / "nova-pagina.md").exists()
    assert "Atualizando" not in (brain / "wiki" / "log.md").read_text(encoding="utf-8")
    assert "Criando página nova" in (brain / "wiki" / "log.md").read_text(encoding="utf-8")
    assert "nova-pagina.md" in (brain / "wiki" / "index.md").read_text(encoding="utf-8")


def test_wiki_update_requires_content(client):
    """TASK-004: PUT /wiki valida corpo com WikiPageRequest (content obrigatório)."""
    c, _ = client
    r = c.put("/wiki/p.md", json={"summary": "sem content"})
    assert r.status_code == 422
    r2 = c.put("/wiki/p.md", json={"content": ""})
    assert r2.status_code == 422


def test_search_result_has_score():
    """SearchResult carrega score do ranking (RRF)."""
    from src.models import SearchResult

    result = SearchResult(source="raw", path="a.md", snippet="s", matched_terms=[])
    assert result.score == 0.0


def test_search_rejects_invalid_mode(client):
    """GET /search com mode inválido -> 422."""
    c, _ = client
    assert c.get("/search", params={"q": "x", "mode": "magico"}).status_code == 422


def test_search_accepts_modes_and_defaults_to_hybrid(client):
    """GET /search aceita mode=bm25|vector|hybrid (default hybrid)."""
    c, brain = client
    (brain / "raw" / "nota-modo.md").write_text(
        "---\n---\nConteúdo sobre PostgreSQL e pgvector.\n", encoding="utf-8"
    )
    for params in (
        {"q": "postgresql"},
        {"q": "postgresql", "mode": "bm25"},
        {"q": "postgresql", "mode": "vector"},
        {"q": "postgresql", "mode": "hybrid"},
    ):
        response = c.get("/search", params=params)
        assert response.status_code == 200, params
        data = response.json()
        assert "raw" in data and "wiki" in data


def test_search_empty_query(client):
    """E3: GET /search sem q ou q='' -> 200 com listas vazias."""
    c, _ = client
    for params in ({}, {"q": ""}):
        r = c.get("/search", params=params)
        assert r.status_code == 200
        assert r.json() == {"raw": [], "wiki": []}


def test_search_no_results(client):
    """E5: query sem nenhum resultado -> listas vazias, 200."""
    c, brain = client
    (brain / "raw" / "x.md").write_text("---\n---\nConteúdo sobre gatos.\n", encoding="utf-8")
    r = c.get("/search", params={"q": "termoinexistentexyz", "mode": "bm25"})
    assert r.status_code == 200
    assert r.json() == {"raw": [], "wiki": []}


def test_search_endpoint(client):
    """GET /search?q= busca em raw e wiki."""
    c, brain = client
    (brain / "raw" / "2026-01-01_test.md").write_text(
        "---\nid: t1\n---\nConteúdo sobre postgresql.", encoding="utf-8"
    )
    response = c.get("/search?q=postgresql")
    assert response.status_code == 200
    assert len(response.json()["raw"]) >= 1


def test_search_finds_manual_file_alongside_indexed_one_without_duplicates(client):
    """Arquivo criado fora da API aparece junto de um indexado, sem duplicar."""
    c, brain = client
    capture = c.post("/capture", json={"content": "Conteúdo indexado sobre PostgreSQL.", "title": "Indexado", "tags": []})
    assert capture.status_code == 200

    (brain / "raw" / "manual-misto.md").write_text(
        "---\n---\nConteúdo manual sobre PostgreSQL.\n", encoding="utf-8"
    )

    response = c.get("/search", params={"q": "postgresql", "mode": "hybrid"})
    assert response.status_code == 200
    paths = [r["path"] for r in response.json()["raw"]]
    assert "manual-misto.md" in paths
    assert paths.count("manual-misto.md") == 1


def test_search_omits_deleted_file(client):
    """E8: arquivo apagado some da busca seguinte."""
    c, brain = client
    target = brain / "raw" / "apagavel.md"
    target.write_text("---\n---\nConteúdo único sobre zepelimterms.\n", encoding="utf-8")
    found = c.get("/search", params={"q": "zepelimterms"})
    assert any(r["path"] == "apagavel.md" for r in found.json()["raw"])
    target.unlink()
    gone = c.get("/search", params={"q": "zepelimterms"})
    assert all(r["path"] != "apagavel.md" for r in gone.json()["raw"])


def test_search_case_and_accent_insensitive(client):
    """E14: busca case-insensitive e normalizada (acentos PT-BR)."""
    c, brain = client
    (brain / "raw" / "test.md").write_text(
        "---\n---\nConteúdo sobre indexação e PostgreSQL.\n", encoding="utf-8"
    )
    r = c.get("/search", params={"q": "INDEXACAO", "mode": "bm25"})
    assert r.status_code == 200
    assert len(r.json()["raw"]) >= 1


def test_search_pure_semantic_no_overlap(client):
    """E4: query sem overlap lexical retorna ranking vetorial (não erro)."""
    c, brain = client
    (brain / "raw" / "a.md").write_text(
        "---\n---\nBancos de dados relacionais e índices vetoriais.\n", encoding="utf-8"
    )
    r = c.get("/search", params={"q": "significado profundo oculto", "mode": "hybrid"})
    assert r.status_code == 200
    assert isinstance(r.json()["raw"], list)


def test_health_reports_search_index(client):
    """GET /health expõe modelo e contagem do índice."""
    c, _ = client
    r = c.get("/health")
    data = r.json()
    assert data["status"] == "ok"
    assert "search_index" in data
    assert "model" in data["search_index"]


def test_capture_survives_index_failure(client, monkeypatch):
    """E6: falha de embedding na captura não impede persistir o arquivo."""
    c, brain = client
    import src.api.main as main_module

    def boom(*args, **kwargs):
        raise RuntimeError("embedding fora")

    monkeypatch.setattr(main_module.search_index, "index_document", boom)
    r = c.post("/capture", json={"content": "Nota que deve persistir mesmo sem embedding."})
    assert r.status_code == 200, r.text
    files = [f for f in (brain / "raw").iterdir() if f.suffix == ".md"]
    assert len(files) == 1


def test_put_wiki_traversal_never_writes_outside(client):
    """E9 (API): PUT /wiki/../../ não cria arquivos fora da wiki."""
    c, brain = client
    r = c.put("/wiki/../../fora.md", json={"content": "maligno", "summary": "x"})
    assert r.status_code in (400, 404, 422)
    assert not (brain.parent / "fora.md").exists()
    r2 = c.get("/wiki/../../fora.md")
    assert r2.status_code in (400, 404, 422)
