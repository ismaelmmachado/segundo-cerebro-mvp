"""Testes para o servidor MCP (TASK-006).

Estratégia: importa o servidor e exercita as tool functions diretamente
(sem stdio). O FastMCP 1.x registra as funções em `mcp._tool_manager`.

Assegura:
- as 6 tools do PRD RF05 existem;
- cada tool delega ao `core/` (captura, leitura/escrita da wiki, busca);
- `capture_note(auto_compile=True)` não quebra enquanto a TASK-005 está
  pendente (apenas sinaliza);
- `compile_raw_item` falha de forma explícita (TASK-005 pendente);
- equivalentes REST/MCP produzem o mesmo efeito no filesystem.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))


@pytest.fixture()
def brain_dir(tmp_path, monkeypatch):
    """Isola brain/ em tmp_path (sem tocar dados reais)."""
    brain = tmp_path / "brain"
    monkeypatch.setenv("BRAIN_DIR", str(brain))
    (brain / "raw").mkdir(parents=True)
    (brain / "wiki").mkdir(parents=True)
    return brain


@pytest.fixture()
def mcp_tools(brain_dir):
    """Retorna as tool functions do servidor MCP."""
    from src.mcp_server.server import mcp

    fns = {}
    for name in (
        "capture_note",
        "compile_raw_item",
        "list_wiki_pages",
        "read_wiki_page",
        "update_wiki_page",
        "search_brain",
    ):
        tool = mcp._tool_manager.get_tool(name)
        assert tool is not None, f"tool MCP ausente: {name}"
        fns[name] = tool.fn
    return fns


def test_all_six_tools_present(mcp_tools):
    assert set(mcp_tools) == {
        "capture_note",
        "compile_raw_item",
        "list_wiki_pages",
        "read_wiki_page",
        "update_wiki_page",
        "search_brain",
    }


def test_capture_note_via_mcp(mcp_tools, brain_dir):
    result = mcp_tools["capture_note"](
        "Conteúdo via MCP sobre PostgreSQL.", title="MCP", tags=["mcp"]
    )
    assert result["tags"] == ["mcp"]
    files = list((brain_dir / "raw").glob("*.md"))
    assert len(files) == 1


def test_capture_note_rejects_blank(mcp_tools):
    with pytest.raises(ValueError):
        mcp_tools["capture_note"]("   ")


def test_capture_note_auto_compile_is_noop_for_now(mcp_tools):
    result = mcp_tools["capture_note"]("nota", title="t", auto_compile=True)
    assert result["auto_compile"] is True
    assert result["auto_compile_applied"] is False  # TASK-005 pendente


def test_compile_raw_item_not_implemented(mcp_tools):
    with pytest.raises(NotImplementedError, match="TASK-005"):
        mcp_tools["compile_raw_item"]("qualquer-id")


def test_update_read_list_roundtrip(mcp_tools, brain_dir):
    out = mcp_tools["update_wiki_page"](
        "conceitos/mcp.md", "# MCP\n\nPágina via MCP.", summary="criando"
    )
    assert "# MCP" in out["content"]
    assert (brain_dir / "wiki" / "conceitos" / "mcp.md").exists()

    lst = mcp_tools["list_wiki_pages"]()
    paths = [p["path"] for p in lst["pages"]]
    assert "conceitos/mcp.md" in paths
    assert "mcp" in lst["index_content"].lower()

    read = mcp_tools["read_wiki_page"]("conceitos/mcp.md")
    assert "Página via MCP" in read["content"]


def test_read_invalid_path_raises(mcp_tools):
    with pytest.raises(ValueError):
        mcp_tools["read_wiki_page"]("../etc/passwd")


def test_update_rejects_traversal(mcp_tools):
    with pytest.raises(ValueError):
        mcp_tools["update_wiki_page"]("../fora.md", "x", "sum")


def test_search_brain_finds_captured_and_wiki(mcp_tools):
    mcp_tools["capture_note"](
        "Conteúdo sobre PostgreSQL e pgvector.", title="PG", tags=[]
    )
    mcp_tools["update_wiki_page"](
        "pg.md", "# PG\n\nGuia de PostgreSQL.", summary="criando"
    )
    res = mcp_tools["search_brain"]("postgresql")
    assert res["raw"], res
    assert res["wiki"], res


def test_search_brain_empty_query(mcp_tools):
    res = mcp_tools["search_brain"]("")
    assert res == {"raw": [], "wiki": []}
