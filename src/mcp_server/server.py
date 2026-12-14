"""Servidor MCP (Model Context Protocol) do Segundo Cérebro.

Spec R21: tools são adaptadores finos sobre a camada `core/` — nenhuma
regra de negócio duplicada entre REST e MCP.

Tools (PRD RF05):
- `capture_note`, `compile_raw_item`, `list_wiki_pages`,
  `read_wiki_page`, `update_wiki_page`, `search_brain`

`compile_raw_item` depende da compilação por LLM (TASK-005), ainda não
implementada: a tool existe no contrato, mas retorna erro explicativo
enquanto 005 não entra.
"""

import logging
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# Garantir que `src/` está no path (rodar como script ou módulo).
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for _p in (str(PROJECT_ROOT), str(PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

logger = logging.getLogger(__name__)

from src.api.main import search_index  # noqa: E402 — índice compartilhado
from src.core import storage  # noqa: E402
from src.core.search_index import reindex_from_brain  # noqa: E402
from src import config  # noqa: E402

mcp = FastMCP("Segundo Cérebro")


# ---------------------------------------------------------------------------
# Helpers (compartilhados REST/MCP — indexação best-effort, como na API)
# ---------------------------------------------------------------------------


def _index_doc(source_type: str, source_path: str, title: str, content: str, tags: list) -> None:
    """Indexa best-effort: captura nunca falha por causa do embedding."""
    try:
        search_index.index_document(
            source_type=source_type,
            source_path=source_path,
            title=title,
            content=content,
            tags=tags,
        )
    except Exception:
        logger.exception("Falha ao indexar %s %s", source_type, source_path)


def _raise_if_error(result: dict) -> None:
    if "error" in result:
        raise ValueError(result["error"])


# ---------------------------------------------------------------------------
# Tools MCP
# ---------------------------------------------------------------------------


@mcp.tool()
def capture_note(
    content: str, title: str = "", tags: list[str] | None = None, auto_compile: bool = True
) -> dict:
    """Captura uma nota em `brain/raw/` (com frontmatter YAML) e indexa.

    Args:
        content: Conteúdo da nota (Markdown).
        title: Título opcional (fallback: slug dos 50 primeiros caracteres).
        tags: Tags associadas.
        auto_compile: Compilação automática na wiki. TASK-005 ainda não
            implementada: hoje é ignorado (nota fica em `raw/` sem compilar).
    """
    tags = tags or []
    if not content or not content.strip():
        raise ValueError("content não pode ser vazio ou só espaços")
    result = storage.capture_note(content=content, title=title, tags=tags)
    path_name = Path(result["file_path"]).name
    _index_doc("raw", path_name, title, content, tags)
    out = dict(result)
    out["auto_compile"] = auto_compile
    if auto_compile:
        out["auto_compile_applied"] = False
        out["auto_compile_note"] = (
            "Compilação por LLM (TASK-005) ainda não implementada; "
            "a nota ficou em raw/ sem compilar."
        )
    return out


@mcp.tool()
def compile_raw_item(raw_id: str) -> dict:
    """Compila um item de `raw/` para a wiki (cria/atualiza página).

    Depende da TASK-005 (compilação por LLM), ainda não implementada.
    """
    raise NotImplementedError(
        "Compilação por LLM (TASK-005) ainda não implementada; "
        "use update_wiki_page para editar páginas manualmente."
    )


@mcp.tool()
def list_wiki_pages() -> dict:
    """Lista as páginas da wiki e devolve o conteúdo de `index.md`."""
    storage.ensure_dirs()
    pages = storage.list_wiki_pages()
    index_path = config.get_wiki_dir() / "index.md"
    index_content = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    return {"pages": pages, "index_content": index_content}


@mcp.tool()
def read_wiki_page(path: str) -> dict:
    """Lê uma página da wiki pelo caminho relativo (ex.: `conceitos/x.md`)."""
    result = storage.read_wiki_page(path)
    _raise_if_error(result)
    return {"path": result["path"], "content": result["content"]}


@mcp.tool()
def update_wiki_page(
    path: str, content: str, summary: str = "", expected_sha256: str | None = None
) -> dict:
    """Cria/atualiza página da wiki (log + index). Concorrência otimista (TASK-008):
    com ``expected_sha256`` divergente do conteúdo atual, a escrita é abortada."""
    if not content or not content.strip():
        raise ValueError("content não pode ser vazio ou só espaços")
    try:
        result = storage.update_wiki_page(
            path=path, content=content, summary=summary, expected_sha256=expected_sha256
        )
    except storage.WikiConflictError as e:
        raise ValueError(str(e))
    _raise_if_error(result)
    _index_doc("wiki", Path(path).name, Path(path).stem, content, [])
    return {"path": result["path"], "content": result["content"]}


@mcp.tool()
def audit_wiki() -> dict:
    """Relatório de auditoria da wiki (TASK-008): links quebrados, páginas
    órfãs, páginas oversized e notas raw não compiladas."""
    from src.core.wiki_gardener import audit_wiki as _audit

    return _audit(config.get_brain_dir())


@mcp.tool()
def search_brain(query: str, mode: str = "hybrid") -> dict:
    """Busca em `raw/` e `wiki/` (BM25 + vetorial, RRF por padrão).

    Sincroniza o índice a partir do filesystem antes de consultar
    (mesmo comportamento do REST).
    """
    # Aceita camelCase legado (PRD) e garante modo válido.
    if mode not in ("bm25", "vector", "hybrid"):
        raise ValueError(f"mode inválido: {mode!r} (use bm25, vector, hybrid)")
    reindex_from_brain(search_index, config.get_brain_dir())
    hits = search_index.search(query, mode=mode)
    raw_results = [
        {
            "source": h.source_type,
            "path": h.source_path,
            "snippet": h.snippet,
            "matched_terms": h.matched_terms,
            "score": h.score,
        }
        for h in hits
        if h.source_type == "raw"
    ]
    wiki_results = [
        {
            "source": h.source_type,
            "path": h.source_path,
            "snippet": h.snippet,
            "matched_terms": h.matched_terms,
            "score": h.score,
        }
        for h in hits
        if h.source_type == "wiki"
    ]
    return {"raw": raw_results, "wiki": wiki_results}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run()
