"""Aplicação FastAPI — Segundo Cérebro MVP.

Endpoints:
- GET /health — status do serviço (+ estado do índice de busca)
- POST /capture — capturar nota em brain/raw/ e indexar
- GET /wiki — índice da wiki
- GET /wiki/{path:path} — ler página wiki
- PUT /wiki/{path:path} — criar/atualizar página wiki e indexar
- GET /search?q=&mode= — busca bm25|vector|hybrid (default hybrid)
- POST /search/reindex — reconstruir o índice a partir de brain/
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Body, Query

import sys
src_path = str(Path(__file__).resolve().parent.parent.parent / "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

from src.core.storage import (
    WikiConflictError,
    capture_note as storage_capture_note,
    list_wiki_pages as storage_list_wiki_pages,
    read_wiki_page as storage_read_wiki_page,
    update_wiki_page as storage_update_wiki_page,
    ensure_dirs as storage_ensure_dirs,
)
from src.core.wiki_gardener import audit_wiki

logger = logging.getLogger(__name__)

try:
    from .. import config
except ImportError:  # import direto quando src/ está no sys.path
    import config

from src.core.search_index import (
    FakeEmbedder,
    InMemorySearchIndex,
    SentenceTransformerEmbedder,
    reindex_from_brain,
)
from src.models import (
    CaptureRequest,
    CaptureResponse,
    WikiPage,
    WikiIndex,
    SearchResult,
    WikiPageRequest,
)

SearchMode = Literal["bm25", "vector", "hybrid"]


def _build_index() -> InMemorySearchIndex:
    """Índice compartilhado da aplicação.

    Atrás de EMBEDDER=sentence-transformer fica o modelo canônico
    (multilingual-e5-small, decisão do spike). O default é o
    FakeEmbedder determinístico: a aplicação sobe e os testes rodam
    sem rede nem download de modelo; troque a env var para produção.
    """
    if config.is_sentence_transformer():
        embedder = SentenceTransformerEmbedder()
    else:
        embedder = FakeEmbedder()
    return InMemorySearchIndex(embedder)


search_index = _build_index()


def _hit_to_result(hit) -> SearchResult:
    return SearchResult(
        source=hit.source_type,
        path=hit.source_path,
        snippet=hit.snippet,
        matched_terms=hit.matched_terms,
        score=hit.score,
    )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    storage_ensure_dirs()
    reindex_from_brain(search_index, config.get_brain_dir())
    yield


app = FastAPI(title="Segundo Cérebro — MVP", version="0.2.0", lifespan=lifespan)


@app.get("/health")
def health():
    """Status do serviço e do índice de busca."""
    return {
        "status": "ok",
        "search_index": {
            "model": search_index.embedding_model,
            "documents": search_index.document_count,
        },
    }


@app.post("/capture", response_model=CaptureResponse)
def capture(request: CaptureRequest):
    """Capturar nota em brain/raw/ com frontmatter YAML e indexar."""
    result = storage_capture_note(
        content=request.content,
        title=request.title,
        tags=request.tags,
    )
    try:
        search_index.index_document(
            source_type="raw",
            source_path=Path(result["file_path"]).name,
            title=request.title,
            content=request.content,
            tags=request.tags,
        )
    except Exception:
        # Arquivo já foi gravado (fonte da verdade). A reindexação
        # posterior corrige o índice; captura nunca falha por embedding,
        # mas a falha é observável no log.
        logger.exception("Falha ao indexar captura %s", result["file_path"])
    return CaptureResponse(
        id=result["id"],
        created_at=result["created_at"],
        file_path=result["file_path"],
        source=result["source"],
        tags=result["tags"],
    )


@app.get("/wiki", response_model=WikiIndex)
def wiki_index():
    """Retornar índice e lista de páginas da wiki."""
    pages = storage_list_wiki_pages()
    index_content = (config.get_wiki_dir() / "index.md")
    return WikiIndex(
        pages=pages,
        index_content=index_content.read_text(encoding="utf-8")
        if index_content.exists()
        else "",
    )


@app.post("/wiki/audit")
def wiki_audit():
    """Relatório determinístico de saúde da wiki (TASK-008, Wiki Gardener)."""
    return audit_wiki(config.get_brain_dir())


@app.get("/wiki/{path:path}", response_model=WikiPage)
def read_wiki_route(path: str):
    """Ler conteúdo de uma página wiki específica."""
    result = storage_read_wiki_page(path)
    if "error" in result:
        msg = result["error"]
        code = 400 if str(msg).startswith("Invalid path") else 404
        raise HTTPException(status_code=code, detail=msg)
    return WikiPage(path=result["path"], content=result["content"])


@app.put("/wiki/{path:path}", response_model=WikiPage)
def write_wiki_route(
    path: str,
    body: WikiPageRequest,
):
    """Criar ou atualizar uma página wiki (409 em conflito de concorrência otimista)."""
    try:
        result = storage_update_wiki_page(
            path=path,
            content=body.content,
            summary=body.summary,
            expected_sha256=body.expected_sha256,
        )
    except WikiConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if "error" in result:
        msg = result["error"]
        code = 400 if str(msg).startswith("Invalid path") else 404
        raise HTTPException(status_code=code, detail=msg)
    try:
        search_index.index_document(
            source_type="wiki",
            source_path=Path(path).name,
            title=Path(path).stem,
            content=body.content,
            tags=[],
        )
    except Exception:
        logger.exception("Falha ao indexar página wiki %s", path)
    return WikiPage(path=result["path"], content=result["content"])


@app.post("/search/reindex")
def reindex():
    """Reconstruir o índice de busca a partir de brain/raw/ e brain/wiki/."""
    return reindex_from_brain(search_index, config.get_brain_dir())


@app.get("/search")
def search(
    q: str = Query(default="", description="Termo de busca"),
    mode: SearchMode = Query(default="hybrid", description="bm25 | vector | hybrid"),
):
    """Busca híbrida (default) em brain/raw/ e brain/wiki/.

    Retrocompatível: sem `mode`, responde como antes (listas `raw`/`wiki`),
    agora ordenadas pelo ranking fundido (RRF) do índice compartilhado.

    Antes de consultar, sincroniza incrementalmente o índice com o
    filesystem (a fonte da verdade): arquivos novos/alterados são
    indexados, apagados são removidos, inalterados são pulados por hash.
    """
    reindex_from_brain(search_index, config.get_brain_dir())
    hits = search_index.search(q, mode=mode)

    raw_results = [_hit_to_result(h) for h in hits if h.source_type == "raw"]
    wiki_results = [_hit_to_result(h) for h in hits if h.source_type == "wiki"]
    return {"raw": raw_results, "wiki": wiki_results}
