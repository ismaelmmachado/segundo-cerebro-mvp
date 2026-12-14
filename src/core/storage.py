"""Core storage operations for Segundo Cérebro MVP.

Responsável por:
- Leitura/escrita em brain/raw/ (notas brutas)
- Leitura/escrita em brain/wiki/ (páginas compiladas/manuais)
- Busca textual case-insensitive
- Geração de index.md
"""

import os
import re
import yaml
from datetime import datetime, timezone
from pathlib import Path

try:
    from unidecode import unidecode
except ImportError:
    def unidecode(text):  # fallback
        return text


# Resolver caminhos relativos à raiz do projeto (onde está brain/)
# src/core/storage.py -> raiz do projeto
PROJECT_ROOT = Path(__file__).parent.parent.parent
BRAIN_DIR = PROJECT_ROOT / "brain"
RAW_DIR = BRAIN_DIR / "raw"
WIKI_DIR = BRAIN_DIR / "wiki"


def ensure_dirs():
    """Criar brain/raw/ e brain/wiki/ se não existirem."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    WIKI_DIR.mkdir(parents=True, exist_ok=True)


def slugify(text: str) -> str:
    """Converte um título em slug (lowercase, hífens, sem acentos)."""
    text = unidecode(text)
    text = re.sub(r"[^a-zA-Z0-9\s\-]", "", text)
    text = text.lower().strip()
    text = re.sub(r"[\s]+", "-", text)
    # Remover hífens múltiplos
    text = re.sub(r"-+", "-", text)
    return text


def capture_note(content: str, title: str = "", tags: list = None) -> dict:
    """Capturar nota em brain/raw/ com frontmatter YAML.

    Retorna dict com metadata: id, created_at, file_path, source, tags.
    """
    if tags is None:
        tags = []
    ensure_dirs()
    now = datetime.now(timezone.utc)
    slug = slugify(title) if title else slugify(content[:50])
    timestamp = now.strftime("%Y-%m-%d_%H%M%S")
    filename = f"{timestamp}_{slug}.md"
    file_path = RAW_DIR / filename

    metadata = {
        "id": str(hash(file_path)),
        "created_at": now.isoformat(),
        "source": "capture",
        "tags": tags,
    }

    frontmatter = {
        "id": metadata["id"],
        "created_at": metadata["created_at"],
        "source": metadata["source"],
        "tags": metadata["tags"],
    }

    lines = ["---\n"]
    lines.append(yaml.dump(frontmatter, default_flow_style=False))
    lines.append("---\n")
    lines.append(content)

    file_path.write_text("\n".join(lines), encoding="utf-8")

    return {
        "id": metadata["id"],
        "created_at": metadata["created_at"],
        "file_path": str(file_path),
        "source": metadata["source"],
        "tags": metadata["tags"],
    }


def list_wiki_pages() -> list[dict]:
    """Listar páginas da wiki, retornando path e metadata (data de criação)."""
    ensure_dirs()
    pages = []
    if not WIKI_DIR.exists():
        return pages
    for f in sorted(WIKI_DIR.glob("*.md")):
        # log.md não é uma página wiki
        if f.name == "log.md":
            continue
        metadata = {
            "path": f.name,
            "created_at": datetime.fromtimestamp(f.stat().st_ctime).isoformat(),
        }
        # Tentar ler frontmatter se existir
        try:
            text = f.read_text(encoding="utf-8")
            if text.startswith("---\n"):
                parts = text.split("---\n", 2)
                if len(parts) >= 2:
                    frontmatter = yaml.safe_load(parts[1])
                    if frontmatter and frontmatter.get("title"):
                        metadata["title"] = frontmatter["title"]
        except Exception:
            pass
        pages.append(metadata)
    return pages


def read_wiki_page(path: str) -> dict:
    """Ler página wiki específica pelo seu slug/caminho."""
    ensure_dirs()
    file_path = WIKI_DIR / path
    if not file_path.exists():
        return {"error": f"Page not found: {path}"}
    content = file_path.read_text(encoding="utf-8")
    return {"path": path, "content": content}


def update_wiki_page(path: str, content: str, summary: str = "") -> dict:
    """Criar ou atualizar página wiki, registrando no log.md."""
    ensure_dirs()
    file_path = WIKI_DIR / path
    file_path.parent.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    # Escrever conteúdo
    file_path.write_text(content, encoding="utf-8")

    # Registrar no log
    log_path = WIKI_DIR / "log.md"
    entry = f"- {now.isoformat()} - {summary} - {path}\n"
    if log_path.exists():
        # Append
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write(entry)
    else:
        # Criar novo
        log_path.write_text(entry, encoding="utf-8")

    return read_wiki_page(path)


def search_brain(query: str) -> dict:
    """Busca textual case-insensitive por palavras-chave e tags em brain/raw/ e brain/wiki/.

    Returns matches from both raw and wiki directories.
    """
    ensure_dirs()
    query_lower = query.lower()
    results = {"raw": [], "wiki": []}

    # Buscar em raw/
    if RAW_DIR.exists():
        for f in RAW_DIR.glob("*.md"):
            try:
                content = f.read_text(encoding="utf-8")
                if query_lower in content.lower():
                    # Extrair snippet (primeira linha com match)
                    snippet = extract_snippet(content, query)
                    results["raw"].append({
                        "path": f.name,
                        "snippet": snippet,
                        "matched_terms": _find_match_terms(content, query),
                    })
            except Exception:
                pass

    # Buscar em wiki/
    if WIKI_DIR.exists():
        for f in WIKI_DIR.glob("*.md"):
            try:
                content = f.read_text(encoding="utf-8")
                if query_lower in content.lower():
                    snippet = extract_snippet(content, query)
                    results["wiki"].append({
                        "path": f.name,
                        "snippet": snippet,
                        "matched_terms": _find_match_terms(content, query),
                    })
            except Exception:
                pass

    return results


def extract_snippet(content: str, query: str, max_chars: int = 120) -> str:
    """Extrair um snippet ao redor da primeira ocorrência da query."""
    query_lower = query.lower()
    content_lower = content.lower()
    idx = content_lower.find(query_lower)
    if idx == -1:
        return ""
    start = max(0, idx - 60)
    end = min(len(content), idx + len(query) + 60)
    snippet = content[start:end]
    # Truncation indicators
    if start > 0:
        snippet = "..." + snippet
    if end < len(content):
        snippet = snippet + "..."
    return snippet


def _find_match_terms(content: str, query: str) -> list[str]:
    """Encontrar termos individuais que fizeram match."""
    import re as re_mod
    query_words = re_mod.findall(r"\b\w+\b", query.lower())
    content_lower = content.lower()
    terms = []
    for word in query_words:
        # Busca palavra por palavra
        pattern = r"\b" + re_mod.escape(word) + r"\b"
        matches = re_mod.finditer(pattern, content_lower)
        for m in matches:
            # Encontrar a palavra original (com case preservada)
            original_pattern = r"\b" + re_mod.escape(m.group()) + r"\b"
            orig_match = re_mod.search(original_pattern, content)
            if orig_match and orig_match.group() not in terms:
                terms.append(orig_match.group())
    return terms


def generate_index() -> str:
    """Gerar index.md a partir dos arquivos em brain/wiki/."""
    ensure_dirs()
    pages = list_wiki_pages()
    lines = ["# Segundo Cérebro — Índice", ""]
    lines.append("Lista de páginas da wiki compiladas/cadastradas.")
    lines.append("")
    lines.append("| Página | Última atualização |")
    lines.append("|--------|-------------------|")
    for page in pages:
        title = page.get("title", page["path"].replace(".md", "").title())
        updated = page.get("created_at", "")
        lines.append(f"| [{title}]({page['path']}) | {updated} |")
    lines.append("")
    return "\n".join(lines)