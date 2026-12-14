"""Índice de busca da Fase 2 — interface única, implementações plugáveis.
 
Decisões (ver spikes/fase2-embedding-eval/FINDINGS.md):
- Um embedder canônico por índice (trocar o modelo = reindexar tudo).
- Chunking por parágrafos + hash de conteúdo para reindexação idempotente.
- Híbrido = top-K lexical (BM25) + top-K vetorial, fusão por RRF.
- O filesystem (brain/raw/ + brain/wiki/) é a fonte da verdade;
  este índice é um derivado reconstruível a qualquer momento.
 
Implementações:
- InMemorySearchIndex: wiki/busca em processo, sem banco (MVP da Fase 2).
- PgVectorSearchIndex (futuro): mesma interface sobre PostgreSQL+pgvector.
"""
 
import hashlib
import math
import os
import re
import unicodedata
import yaml
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Protocol, Tuple, Dict, Optional
 
 
# ---------------------------------------------------------------------------
# Embedders
# ---------------------------------------------------------------------------
 
class Embedder(Protocol):
    """Embedder protocol."""
    
    model_name: str
    dimension: int
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]: ...
    def embed_query(self, text: str) -> List[float]: ...
 
 
def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", text)
 
 
def _tokens(text: str) -> List[str]:
    return _normalize(text).split()
 
 
class FakeEmbedder:
    """Embedder determinístico para testes (hashing vectors)."""
 
    def __init__(self, dimension: int = 384, model_name: str = "fake-embedder"):
        self.dimension = dimension
        self.model_name = model_name
        self.calls = 0
 
    def _vector(self, text: str) -> List[float]:
        vec = [0.0] * self.dimension
        for token in _tokens(text):
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            vec[h % self.dimension] += 1.0
            vec[(h // 7) % self.dimension] += 0.5
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]
 
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        self.calls += len(texts)
        return [self._vector(t) for t in texts]
 
    def embed_query(self, text: str) -> List[float]:
        return self._vector(text)
 
 
class SentenceTransformerEmbedder:
    """Embedder real via sentence-transformers (modelo canônico: e5-small)."""
 
    def __init__(self, model_name: str = "intfloat/multilingual-e5-small"):
        self.model_name = model_name
        self._model = None
        self.dimension = 384  # confirmado no spike para e5-small
    
    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model
 
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        prefixed = [f"passage: {t}" for t in texts]
        vectors = self.model.encode(
            prefixed, normalize_embeddings=True, show_progress_bar=False
        )
        return vectors.tolist()
 
    def embed_query(self, text: str) -> List[float]:
        vectors = self.model.encode(
            [f"query: {text}"], normalize_embeddings=True, show_progress_bar=False
        )
        return vectors.tolist()[0]
 
 
# ---------------------------------------------------------------------------
# Chunking + hashing
# ---------------------------------------------------------------------------
 
def chunk_text(text: str, max_chars: int = 1200) -> List[str]:
    """Divide por parágrafos; parágrafos longos são fatiados por janela.
 
    Não usa tokenizer de modelo (o teto de tokens varia por embedder);
    `max_chars` é um limite conservador e agnóstico.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[str] = []
    buffer = ""
    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            for start in range(0, len(paragraph), max_chars):
                chunks.append(paragraph[start : start + max_chars].strip())
            continue
        candidate = f"{buffer}\n\n{paragraph}" if buffer else paragraph
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            chunks.append(buffer)
            buffer = paragraph
    if buffer:
        chunks.append(buffer)
    return [c for c in chunks if c]
 
 
def _canonical(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
 
 
def content_hash(text: str) -> str:
    """SHA-256 do texto normalizado (espaços colapsados)."""
    return hashlib.sha256(_canonical(text).encode("utf-8")).hexdigest()
 
 
def document_hash(title: str, content: str, tags: list[str]) -> str:
    material = f"{title}\x00{_canonical(content)}\x00{','.join(sorted(tags))}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()
 
 
# ---------------------------------------------------------------------------
# Índice
# ---------------------------------------------------------------------------
 
VALID_MODES = ("bm25", "vector", "hybrid")
 
 
@dataclass
class SearchHit:
    source_type: str
    source_path: str
    title: str
    snippet: str
    matched_terms: List[str]
    score: float = 0.0
 
 
@dataclass
class _Chunk:
    source_type: str
    source_path: str
    title: str
    text: str
    tags: List[str]
    embedding: List[float]
    chunk_index: int = 0
 
 
@dataclass
class _IndexedDocument:
    source_type: str
    source_path: str
    doc_hash: str
    chunks: List[_Chunk] = field(default_factory=list)
 
 
class SearchIndex(Protocol):
    """Fronteira do índice. Testes e API dependem só disto."""
 
    embedding_model: str
    
    @property
    def document_count(self) -> int: ...
 
    def index_document(
        self,
        source_type: str,
        source_path: str,
        title: str,
        content: str,
        tags: List[str] | None = None,
    ) -> dict: ...
 
    def remove_document(self, source_type: str, source_path: str) -> bool: ...
 
    def search(self, query: str, mode: str = "hybrid", limit: int = 10) -> List[SearchHit]: ...
 
 
def _cosine(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))
 
 
class InMemorySearchIndex:
    """Índice em memória: BM25 sobre chunks + cosseno + fusão RRF."""
 
    def __init__(self, embedder: Embedder):
        self.embedder = embedder
        self.embedding_model = embedder.model_name
        self._documents: Dict[Tuple[str, str], _IndexedDocument] = {}
 
    @property
    def document_count(self) -> int:
        return len(self._documents)
 
    # -- escrita -----------------------------------------------------------
 
    def index_document(
        self,
        source_type: str,
        source_path: str,
        title: str,
        content: str,
        tags: List[str] | None = None,
    ) -> dict:
        tags = tags or []
        doc_hash = document_hash(title, content, tags)
        key = (source_type, source_path)
        existing = self._documents.get(key)
        if existing and existing.doc_hash == doc_hash:
            return {"indexed": False, "skipped": True, "chunks": len(existing.chunks)}
 
        body = f"{title}\n\n{content}".strip()
        texts = chunk_text(body)
        vectors = self.embedder.embed_documents(texts)
        chunks = [
            _Chunk(source_type, source_path, title, text, list(tags), vec, i)
            for i, (text, vec) in enumerate(zip(texts, vectors))
        ]
        self._documents[key] = _IndexedDocument(source_type, source_path, doc_hash, chunks)
        return {"indexed": True, "skipped": False, "chunks": len(chunks)}
 
    def remove_document(self, source_type: str, source_path: str) -> bool:
        return self._documents.pop((source_type, source_path), None) is not None
 
    # -- rankings ----------------------------------------------------------
 
    def _all_chunks(self) -> List[_Chunk]:
        return [c for doc in self._documents.values() for c in doc.chunks]
 
    def _bm25_ranking(self, query: str, limit: int) -> List[_Chunk]:
        chunks = self._all_chunks()
        if not chunks:
            return []
        docs_tokens = [_tokens(f"{c.title} {c.text} {' '.join(c.tags)}") for c in chunks]
        df: Counter = Counter()
        for toks in docs_tokens:
            df.update(set(toks))
        avg_len = sum(len(t) for t in docs_tokens) / len(docs_tokens)
        k1, b = 1.5, 0.75
        scored = []
        for chunk, toks in zip(chunks, docs_tokens):
            tf = Counter(toks)
            score = 0.0
            for term in _tokens(query):
                if term in tf:
                    idf = math.log(1 + (len(chunks) - df[term] + 0.5) / (df[term] + 0.5))
                    score += idf * tf[term] * (k1 + 1) / (
                        tf[term] + k1 * (1 - b + b * len(toks) / avg_len)
                    )
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda item: -item[0])
        return [c for _, c in scored[:limit]]
 
    def _vector_ranking(self, query: str, limit: int) -> List[_Chunk]:
        chunks = self._all_chunks()
        if not chunks:
            return []
        qv = self.embedder.embed_query(query)
        scored = sorted(chunks, key=lambda c: -_cosine(qv, c.embedding))
        return scored[:limit]
 
    # -- busca pública -----------------------------------------------------
 
    def search(self, query: str, mode: str = "hybrid", limit: int = 10) -> List[SearchHit]:
        if mode not in VALID_MODES:
            raise ValueError(f"mode inválido: {mode!r} (use {VALID_MODES})")
 
        if mode in ("bm25", "vector"):
            ranking = (
                self._bm25_ranking(query, limit)
                if mode == "bm25"
                else self._vector_ranking(query, limit)
            )
            return self._to_hits([(chunk, 1.0) for chunk in ranking], query)[:limit]
 
        # Híbrido: funde BM25 + vetorial por RRF ponderado — mas apenas
        # quando o lexical tem overlap real com a query. Sem overlap,
        # fundir com um ranking sem sinal só contamina o resultado
        # (medido no spike: vetor 0.917 -> híbrido 0.605). Nesse caso,
        # retorna o ranking vetorial puro.
        bm25_ranking = self._bm25_ranking(query, limit)
        query_terms = set(_tokens(query))
        bm25_hits = sum(
            1 for c in bm25_ranking if query_terms & set(_tokens(c.text))
        )
        if bm25_hits == 0:
            ranking = self._vector_ranking(query, limit)
            return self._to_hits([(chunk, 1.0) for chunk in ranking], query)[:limit]
 
        vector_ranking = self._vector_ranking(query, limit)
        k_const = 60
        chunk_scores: Counter = Counter()
        chunk_by_id: Dict[int, _Chunk] = {}
        for pos, chunk in enumerate(bm25_ranking, start=1):
            chunk_scores[id(chunk)] += 1.0 / (k_const + pos)
            chunk_by_id[id(chunk)] = chunk
        for pos, chunk in enumerate(vector_ranking, start=1):
            chunk_scores[id(chunk)] += 0.9 * (1.0 / (k_const + pos))
            chunk_by_id[id(chunk)] = chunk
 
        # Um hit por documento: fica o melhor chunk, pelo score fundido.
        doc_scores: Dict[Tuple[str, str], Tuple[float, _Chunk]] = {}
        for cid, score in chunk_scores.items():
            chunk = chunk_by_id[cid]
            key = (chunk.source_type, chunk.source_path)
            if key not in doc_scores or score > doc_scores[key][0]:
                doc_scores[key] = (score, chunk)
 
        ordered = sorted(doc_scores.values(), key=lambda item: -item[0])[:limit]
        return self._to_hits([(chunk, score) for score, chunk in ordered], query)
 
    def _to_hits(self, scored_chunks: List[Tuple[_Chunk, float]], query: str) -> List[SearchHit]:
        """Converte (chunk, score) en hits — um por documento, na ordem dada."""
        query_terms = set(_tokens(query))
        seen: Set[Tuple[str, str]] = set()
        hits: List[SearchHit] = []
        for chunk, score in scored_chunks:
            key = (chunk.source_type, chunk.source_path)
            if key in seen:
                continue
            seen.add(key)
            hits.append(
                SearchHit(
                    source_type=chunk.source_type,
                    source_path=chunk.source_path,
                    title=chunk.title,
                    snippet=_snippet(chunk.text, query),
                    matched_terms=sorted(query_terms & set(_tokens(chunk.text))),
                    score=score,
                )
            )
        return hits
 
 
def _snippet(text: str, query: str, width: int = 140) -> str:
    terms = _tokens(query)
    lowered = _normalize(text)
    for term in terms:
        idx = lowered.find(term)
        if idx >= 0:
            start = max(0, idx - width // 3)
            snippet = text[start : start + width].strip()
            return ("…" if start > 0 else "") + snippet + ("…" if start + width < len(text) else "")
    return text[:width].strip()
 
 
# ---------------------------------------------------------------------------
# Reindexação a partir do filesystem (fonte da verdade)
# ---------------------------------------------------------------------------
 
def _parse_markdown_file(path: Path, source_type: str) -> dict:
    raw = path.read_text(encoding="utf-8")
    frontmatter: dict = {}
    body = raw
    if raw.startswith("---\n"):
        parts = raw.split("---\n", 2)
        if len(parts) == 3:
            try:
                frontmatter = yaml.safe_load(parts[1]) or {}
            except yaml.YAMLError:
                frontmatter = {}
            body = parts[2]
    title = (
        str(frontmatter.get("title") or "").strip()
        or _first_heading(body)
        or path.stem
    )
    tags = frontmatter.get("tags") or []
    return {
        "source_type": source_type,
        "source_path": path.name,
        "title": title,
        "content": body.strip(),
        "tags": [str(t) for t in tags],
    }
 
 
def _first_heading(body: str) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return ""
 
 
def reindex_from_brain(index, brain_dir: Path) -> dict:
    """Reconstrói/atualiza o índice a partir de brain/raw/ e brain/wiki/.
 
    - Documento novo/alterado (hash diferente) → (re)indexado.
    - Documento inalterado → pulado (zero embeddings novos).
    - Arquivo apagado → documento removido do índice.
    - Modelo de embedding trocado → tudo reindexado.
    """
    brain_dir = Path(brain_dir)
    summary = {"indexed": 0, "skipped": 0, "removed": 0, "model": index.embedding_model}
 
    if getattr(index, "embedding_model", None) != index.embedder.model_name:
        for key in list(index._documents):
            index.remove_document(*key)
        index.embedding_model = index.embedder.model_name
 
    seen: Set[Tuple[str, str]] = set()
    for source_type, subdir in (("raw", "raw"), ("wiki", "wiki")):
        directory = brain_dir / subdir
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.md")):
            # index.md e log.md não são documentos da wiki (spec R8)
            if path.name in ("log.md", "index.md"):
                continue
            doc = _parse_markdown_file(path, source_type)
            key = (doc["source_type"], doc["source_path"])
            seen.add(key)
            result = index.index_document(
                doc["source_type"], doc["source_path"], doc["title"],
                doc["content"], doc["tags"],
            )
            summary["indexed" if result["indexed"] else "skipped"] += 1
 
    for key in list(index._documents):
        if key not in seen:
            index.remove_document(*key)
            summary["removed"] += 1
 
    return summary