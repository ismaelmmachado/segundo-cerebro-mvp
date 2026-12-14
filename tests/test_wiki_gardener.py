"""Testes da TASK-008 — Wiki Gardener (auditoria + concorrência otimista).

Cobre:
- links quebrados [[...]] e páginas órfãs;
- páginas oversized (> MAX_PAGE_CHARS) e raws não compilados;
- relatório determinístico (mesma entrada → mesma saída), sem datas;
- endpoint POST /wiki/audit;
- concorrência otimista: update com expected_sha256 divergente → 409
  (API) / WikiConflictError (storage) e o conteúdo é preservado;
- update com hash correto e sem hash continuam funcionando.
"""

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.core.storage import (
    WikiConflictError,
    read_wiki_page,
    update_wiki_page,
)
from src.core.wiki_gardener import audit_wiki


@pytest.fixture(autouse=True)
def _brain_dir(tmp_path, monkeypatch):
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    monkeypatch.setenv("BRAIN_DIR", str(brain))
    return brain


def _write_wiki(brain: Path, rel: str, text: str) -> None:
    p = brain / "wiki" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _write_raw(brain: Path, name: str, text: str) -> None:
    (brain / "raw" / name).write_text(text, encoding="utf-8")


def test_audit_detects_broken_links(_brain_dir):
    _write_wiki(_brain_dir, "a.md", "# A\n\nVer [[b]] e [[inexistente]].\n")
    _write_wiki(_brain_dir, "b.md", "# B\n")
    report = audit_wiki(_brain_dir)
    broken = [x["link"] for x in report["broken_links"]]
    assert broken == ["inexistente"]


def test_audit_detects_orphaned_pages(_brain_dir):
    _write_wiki(_brain_dir, "index-like.md", "# Principal\n\nLink: [[alvo]].\n")
    _write_wiki(_brain_dir, "alvo.md", "# Alvo\n")
    _write_wiki(_brain_dir, "orfa.md", "# Órfã\n\nsem links recebidos.\n")
    report = audit_wiki(_brain_dir)
    orphans = [x["path"] for x in report["orphaned_pages"]]
    assert "orfa.md" in orphans
    assert "alvo.md" not in orphans


def test_audit_detects_oversized_and_uncompiled(_brain_dir):
    _write_wiki(_brain_dir, "grande.md", "# Grande\n\n" + ("x " * 800))
    _write_raw(_brain_dir, "2026-01-01_nota.md", "---\nid: 1\n---\nConteúdo.\n")
    _write_raw(
        _brain_dir,
        "2026-01-02_ok.md",
        "---\nid: 2\ncompiled: true\n---\nCompilada.\n",
    )
    report = audit_wiki(_brain_dir)
    assert [x["path"] for x in report["oversized_pages"]] == ["grande.md"]
    assert [x["path"] for x in report["uncompiled_raws"]] == [
        "2026-01-01_nota.md"
    ]


def test_audit_is_deterministic(_brain_dir):
    _write_wiki(_brain_dir, "a.md", "# A\n\n[[fantasma]]\n")
    _write_raw(_brain_dir, "n.md", "---\nid: 1\n---\nx\n")
    r1 = audit_wiki(_brain_dir)
    r2 = audit_wiki(_brain_dir)
    assert r1 == r2


def test_audit_endpoint():
    from src.api.main import app

    client = TestClient(app)
    response = client.post("/wiki/audit")
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == {
        "broken_links",
        "orphaned_pages",
        "oversized_pages",
        "uncompiled_raws",
    }


def test_optimistic_concurrency_conflict_storage(_brain_dir):
    update_wiki_page("p.md", "# Original\n", summary="criando")
    stale_hash = hashlib.sha256("outro conteúdo".encode("utf-8")).hexdigest()
    with pytest.raises(WikiConflictError):
        update_wiki_page(
            "p.md",
            "# Sobrescrito\n",
            summary="tentativa",
            expected_sha256=stale_hash,
        )
    # Conteúdo original preservado — nunca sobrescreveu silenciosamente.
    assert "# Original" in read_wiki_page("p.md")["content"]


def test_optimistic_concurrency_matching_hash_succeeds(_brain_dir):
    update_wiki_page("p.md", "# Original\n", summary="criando")
    current = hashlib.sha256(
        (_brain_dir / "wiki" / "p.md").read_bytes()
    ).hexdigest()
    result = update_wiki_page(
        "p.md", "# Atualizado\n", summary="ok", expected_sha256=current
    )
    assert "# Atualizado" in result["content"]


def test_optimistic_concurrency_api_409():
    from src.api.main import app

    client = TestClient(app)
    r1 = client.put(
        "/wiki/pagina.md",
        json={"content": "# Original\n", "summary": "criando"},
    )
    assert r1.status_code == 200, r1.text

    wrong = hashlib.sha256("não é isso".encode("utf-8")).hexdigest()
    r2 = client.put(
        "/wiki/pagina.md",
        json={
            "content": "# Tentativa\n",
            "summary": "tentativa",
            "expected_sha256": wrong,
        },
    )
    assert r2.status_code == 409, r2.text

    read = client.get("/wiki/pagina.md")
    assert "# Original" in read.json()["content"]
