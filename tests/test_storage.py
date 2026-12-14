"""Testes para src/core/storage.py — Segundo Cérebro MVP."""

import os
import shutil
import yaml
from pathlib import Path

import pytest

# Base do projeto (= repo root = onde está a pasta brain/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Garantir que src/ está no path para import
import sys
src_path = str(PROJECT_ROOT / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from src.core.storage import (
    capture_note,
    list_wiki_pages,
    read_wiki_page,
    update_wiki_page,
    search_brain,
    generate_index,
    ensure_dirs,
    slugify,
)


def setup_function():
    """Limpar brain/ entre testes e recriar diretórios vazios."""
    for d in ["brain/raw", "brain/wiki"]:
        path = PROJECT_ROOT / d
        if path.exists():
            shutil.rmtree(str(path))
        path.mkdir(parents=True, exist_ok=True)


def test_slugify():
    """slugify deve converter títulos em slugs válidos."""
    assert slugify("Arquitetura Limpa") == "arquitetura-limpa"
    assert slugify("  Espaços e @Símbolos  ") == "espacos-e-simbolos"
    assert slugify("PostgreSQL + pgvector") == "postgresql-pgvector"


def test_capture_note_basic():
    """capture_note deve salvar nota em brain/raw/ com frontmatter YAML."""
    setup_function()

    result = capture_note(
        content="Minha ideia sobre arquitetura limpa",
        title="Arquitetura",
        tags=["design", "systems"],
    )

    assert "id" in result
    assert "created_at" in result
    assert "file_path" in result
    assert result["file_path"].endswith(".md")
    assert result["tags"] == ["design", "systems"]

    # Verificar arquivo criado
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    files = [f for f in os.listdir(str(raw_dir)) if f.endswith(".md")]
    assert len(files) == 1, f"Expected 1 file in brain/raw/, got {files}"

    filepath = raw_dir / files[0]
    content = filepath.read_text(encoding="utf-8")

    # Validar frontmatter YAML
    assert content.startswith("---\n"), f"Expected YAML frontmatter"
    assert content.count("---\n") == 2, "Expected exactly 2 '---' delimiters"

    # Parsear frontmatter
    parts = content.split("---\n")
    metadata = yaml.safe_load(parts[1])

    assert "id" in metadata
    assert "created_at" in metadata
    assert metadata["tags"] == ["design", "systems"]
    assert "source" in metadata

    # Validar timestamp no filename
    assert files[0].startswith("20"), "Filename should start with timestamp"


def test_capture_note_no_title():
    """capture_note sem título deve usar slug do conteúdo."""
    setup_function()

    result = capture_note(content="Nota sem título", tags=["misc"])

    assert "id" in result
    assert "file_path" in result
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    files = [f for f in os.listdir(str(raw_dir)) if f.endswith(".md")]
    assert len(files) == 1
    assert files[0].startswith("20")


def test_list_wiki_pages_empty():
    """list_wiki_pages deve retornar lista vazia quando wiki/ estiver vazio."""
    setup_function()

    pages = list_wiki_pages()
    assert pages == []


def test_list_wiki_pages_with_content():
    """list_wiki_pages deve listar páginas com metadados."""
    setup_function()

    # Criar uma página wiki manualmente
    wiki_dir = PROJECT_ROOT / "brain" / "wiki"
    (wiki_dir / "conceitos.md").write_text(
        "# Conceitos\n\nConteúdo sobre conceitos básicos.", encoding="utf-8"
    )

    pages = list_wiki_pages()
    assert len(pages) == 1
    assert pages[0]["path"] == "conceitos.md"


def test_read_wiki_page():
    """read_wiki_page deve ler conteúdo de página existente."""
    setup_function()

    wiki_dir = PROJECT_ROOT / "brain" / "wiki"
    (wiki_dir / "minha-pagina.md").write_text(
        "# Minha Página\n\nConteúdo de teste.", encoding="utf-8"
    )

    result = read_wiki_page("minha-pagina.md")
    assert result["content"] == "# Minha Página\n\nConteúdo de teste."
    assert result["path"] == "minha-pagina.md"


def test_read_wiki_page_not_found():
    """read_wiki_page deve retornar erro para página inexistente."""
    setup_function()

    result = read_wiki_page("inexistente.md")
    assert "error" in result


def test_update_wiki_page():
    """update_wiki_page deve criar/atualizar página e registrar no log."""
    setup_function()

    wiki_dir = PROJECT_ROOT / "brain" / "wiki"
    log_path = wiki_dir / "log.md"

    result = update_wiki_page(
        "minha-pagina.md",
        "# Conteúdo atualizado\n\nTexto novo aqui.",
        summary="Atualizando conteúdo",
    )

    assert "error" not in result
    assert "# Conteúdo atualizado" in result["content"]

    # Verificar log
    assert log_path.exists()
    log_content = log_path.read_text(encoding="utf-8")
    assert "Atualizando conteúdo" in log_content


def test_search_brain_raw():
    """search_brain deve encontrar texto em brain/raw/."""
    setup_function()

    # Criar nota em raw/
    raw_dir = PROJECT_ROOT / "brain" / "raw"
    (raw_dir / "2026-01-01_nota-test.md").write_text(
        "---\nid: test123\n---\n# Minha ideia\n\nConteúdo sobre postgresql e indexação.",
        encoding="utf-8",
    )

    results = search_brain("postgresql")
    assert len(results["raw"]) >= 1
    assert any(
        "postgresql" in str(r.get("matched_terms", [])) for r in results["raw"]
    )


def test_search_brain_wiki():
    """search_brain deve encontrar texto em brain/wiki/."""
    setup_function()

    # Criar página wiki
    wiki_dir = PROJECT_ROOT / "brain" / "wiki"
    (wiki_dir / "minha-pagina.md").write_text(
        "# Minha Página\n\nEste artigo fala sobre mongodb e indexação.",
        encoding="utf-8",
    )

    results = search_brain("indexação")
    assert len(results["wiki"]) >= 1


def test_search_brain_case_insensitive():
    """search_brain deve ser case-insensitive."""
    setup_function()

    raw_dir = PROJECT_ROOT / "brain" / "raw"
    (raw_dir / "test.md").write_text(
        "---\n---\nConteúdo sobre PostgreSQL.", encoding="utf-8"
    )

    results = search_brain("postgresql")  # lowercase
    assert len(results["raw"]) >= 1


def test_generate_index():
    """generate_index deve criar index.md a partir de brain/wiki/."""
    setup_function()

    wiki_dir = PROJECT_ROOT / "brain" / "wiki"
    (wiki_dir / "conceitos.md").write_text("# Conceitos\n\nConteúdo.", encoding="utf-8")
    (wiki_dir / "projetos.md").write_text("# Projetos\n\nOutro conteúdo.", encoding="utf-8")

    index_content = generate_index()
    assert "Conceitos" in index_content
    assert "Projetos" in index_content
    assert "conceitos.md" in index_content
    assert "projetos.md" in index_content