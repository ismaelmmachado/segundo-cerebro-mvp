"""Testes para src/core/storage.py — Segundo Cérebro MVP (isolados, tmp_path)."""

import uuid
from pathlib import Path

import pytest
import yaml

from src.core.storage import (
    capture_note,
    list_wiki_pages,
    read_wiki_page,
    update_wiki_page,
    generate_index,
    ensure_dirs,
    slugify,
)


@pytest.fixture(autouse=True)
def _brain_dir(tmp_path, monkeypatch):
    """BRAIN_DIR temporário por teste — nunca toca no brain/ real."""
    brain = tmp_path / "brain"
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    monkeypatch.setenv("BRAIN_DIR", str(brain))
    return brain


def test_slugify():
    """slugify deve converter títulos em slugs válidos."""
    assert slugify("Arquitetura Limpa") == "arquitetura-limpa"
    assert slugify("  Espaços e @Símbolos  ") == "espacos-e-simbolos"
    assert slugify("PostgreSQL + pgvector") == "postgresql-pgvector"


def test_capture_note_basic(_brain_dir):
    """capture_note salva nota em brain/raw/ com frontmatter YAML e id UUID."""
    result = capture_note(
        content="Minha ideia sobre arquitetura limpa",
        title="Arquitetura",
        tags=["design", "systems"],
    )

    # id é UUID válido
    uuid.UUID(result["id"])

    raw_dir = _brain_dir / "raw"
    files = [f for f in raw_dir.iterdir() if f.suffix == ".md"]
    assert len(files) == 1

    filepath = raw_dir / files[0].name
    content = filepath.read_text(encoding="utf-8")

    assert content.startswith("---\n")
    assert content.count("---\n") == 2

    parts = content.split("---\n")
    metadata = yaml.safe_load(parts[1])
    assert metadata["id"] == result["id"]
    assert metadata["tags"] == ["design", "systems"]
    assert "source" in metadata

    assert files[0].name.startswith("20")


def test_capture_note_no_title(_brain_dir):
    """capture_note sem título usa slug do conteúdo."""
    result = capture_note(content="Nota sem título", tags=["misc"])
    files = [f for f in (_brain_dir / "raw").iterdir() if f.suffix == ".md"]
    assert len(files) == 1
    assert files[0].name.startswith("20")


def test_capture_note_collision_no_overwrite(_brain_dir, monkeypatch):
    """E2: duas capturas no mesmo segundo/mesmo slug não se sobrescrevem."""
    import datetime as dt_module
    import src.core.storage as storage

    class FakeDateTime(dt_module.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 1, 12, 0, 0, tzinfo=tz)

    monkeypatch.setattr(storage, "datetime", FakeDateTime)

    r1 = capture_note(content="Primeiro conteúdo sobre gatos.", title="Gatos")
    r2 = capture_note(content="Segundo conteúdo sobre cachorros.", title="Gatos")
    assert r1["id"] != r2["id"]
    files = sorted(f.name for f in (_brain_dir / "raw").iterdir())
    assert len(files) == 2
    texts = " ".join(Path(_brain_dir / "raw" / f).read_text(encoding="utf-8") for f in files)
    assert "gatos" in texts and "cachorros" in texts


def test_ensure_dirs_creates_index_and_log(_brain_dir):
    """ensure_dirs cria index.md e log.md (E11/TASK-003)."""
    ensure_dirs()
    assert (_brain_dir / "wiki" / "index.md").exists()
    assert (_brain_dir / "wiki" / "log.md").exists()


def test_list_wiki_pages_empty(_brain_dir):
    """list_wiki_pages vazio quando wiki/ sem páginas."""
    assert list_wiki_pages() == []


def test_list_wiki_pages_with_content(_brain_dir):
    """list_wiki_pages lista páginas com metadados e exclui index/log."""
    wiki_dir = _brain_dir / "wiki"
    (wiki_dir / "conceitos.md").write_text(
        "# Conceitos\n\nConteúdo sobre conceitos básicos.", encoding="utf-8"
    )
    (wiki_dir / "index.md").write_text("# Índice\n", encoding="utf-8")
    (wiki_dir / "log.md").write_text("- x\n", encoding="utf-8")

    pages = list_wiki_pages()
    assert [p["path"] for p in pages] == ["conceitos.md"]


def test_list_wiki_pages_recursive(_brain_dir):
    """Listagem recursiva: subpastas aparecem com path relativo (R11)."""
    wiki_dir = _brain_dir / "wiki"
    sub = wiki_dir / "conceitos"
    sub.mkdir(parents=True)
    (sub / "bancos.md").write_text("# Bancos\n\nConteúdo.", encoding="utf-8")

    pages = list_wiki_pages()
    assert [p["path"] for p in pages] == ["conceitos/bancos.md"]


def test_read_wiki_page(_brain_dir):
    """read_wiki_page lê conteúdo de página existente."""
    wiki_dir = _brain_dir / "wiki"
    (wiki_dir / "minha-pagina.md").write_text(
        "# Minha Página\n\nConteúdo de teste.", encoding="utf-8"
    )

    result = read_wiki_page("minha-pagina.md")
    assert result["content"] == "# Minha Página\n\nConteúdo de teste."
    assert result["path"] == "minha-pagina.md"


def test_read_wiki_page_not_found(_brain_dir):
    """read_wiki_page para inexistente retorna erro (404 na API)."""
    result = read_wiki_page("inexistente.md")
    assert "error" in result


def test_update_wiki_page(_brain_dir):
    """update_wiki_page cria/atualiza, loga e regenera index.md."""
    result = update_wiki_page(
        "minha-pagina.md",
        "# Conteúdo atualizado\n\nTexto novo aqui.",
        summary="Atualizando conteúdo",
    )
    assert "error" not in result
    assert "# Conteúdo atualizado" in result["content"]

    wiki_dir = _brain_dir / "wiki"
    assert "Atualizando conteúdo" in (wiki_dir / "log.md").read_text(encoding="utf-8")
    assert "minha-pagina.md" in (wiki_dir / "index.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("evil", ["../fora.md", "../../etc.md", "/etc/passwd", "a/../../b.md"])
def test_wiki_path_traversal_rejected(_brain_dir, evil):
    """E9: path traversal é rejeitado em leitura e escrita."""
    result = read_wiki_page(evil)
    assert "error" in result

    result = update_wiki_page(evil, "conteúdo maligno")
    assert "error" in result
    # Nada foi escrito fora da wiki
    assert not (_brain_dir.parent / "fora.md").exists()


def test_wiki_subdirectory_page(_brain_dir):
    """Página em subpasta pode ser escrita/lida (R11)."""
    r = update_wiki_page("conceitos/bancos.md", "# Bancos\n\nPostgreSQL.", summary="criando")
    assert "error" not in r
    assert (_brain_dir / "wiki" / "conceitos" / "bancos.md").exists()


def test_generate_index(_brain_dir):
    """generate_index inclui páginas e exclui index.md/log.md."""
    wiki_dir = _brain_dir / "wiki"
    (wiki_dir / "conceitos.md").write_text("# Conceitos\n\nConteúdo.", encoding="utf-8")
    (wiki_dir / "projetos.md").write_text("# Projetos\n\nOutro conteúdo.", encoding="utf-8")

    index_content = generate_index()
    assert "Conceitos" in index_content
    assert "Projetos" in index_content
    assert "conceitos.md" in index_content
    assert "projetos.md" in index_content


def test_ensure_dirs_creates_missing_brain(tmp_path, monkeypatch):
    """E11: brain/ inexistente é criado (raw, wiki, index.md, log.md)."""
    brain = tmp_path / "nao-existe" / "brain"
    monkeypatch.setenv("BRAIN_DIR", str(brain))
    ensure_dirs()
    assert (brain / "raw").is_dir()
    assert (brain / "wiki").is_dir()
    assert (brain / "wiki" / "index.md").exists()
    assert (brain / "wiki" / "log.md").exists()


def test_update_wiki_page_crash_keeps_original(_brain_dir, monkeypatch):
    """R5: crash na escrita atômica não corrompe o arquivo existente."""
    import src.core.storage as storage

    update_wiki_page("p.md", "# Original\n", summary="criando")

    original = (_brain_dir / "wiki" / "p.md").read_text(encoding="utf-8")

    def boom(*args, **kwargs):
        raise OSError("crash simulado")

    monkeypatch.setattr(storage.os, "replace", boom)

    with pytest.raises(OSError):
        update_wiki_page("p.md", "# Conteúdo corrompido?\n", summary="update")

    after = (_brain_dir / "wiki" / "p.md").read_text(encoding="utf-8")
    assert after == original
    # Nenhum arquivo temporário (.tmp) ficou para trás
    leftovers = [f for f in (_brain_dir / "wiki").iterdir() if f.name.endswith(".tmp")]
    assert leftovers == []
