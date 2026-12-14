"""Core storage operations for Segundo Cérebro MVP.

Responsável por:
- Leitura/escrita em brain/raw/ (notas brutas)
- Leitura/escrita em brain/wiki/ (páginas compiladas/manuais)
- Geração de index.md
- Busca via SearchIndex (src/core/search_index.py)

Regras de integridade (spec R5, R9, R10, R11):
- Escrita atômica (temp no mesmo diretório + os.replace).
- id da captura = UUID4; colisão de filename no mesmo segundo não sobrescreve.
- Caminhos de wiki são resolvidos dentro de brain/wiki/ (path traversal rejeitado).
- index.md e log.md são arquivos de sistema, não páginas.
"""

import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

try:
    from unidecode import unidecode
except ImportError:
    def unidecode(text):  # fallback
        return text

try:
    from .. import config
except ImportError:  # import direto quando src/ está no sys.path
    import config


class WikiConflictError(Exception):
    """Conflito de edição concorrente (TASK-008).

    Lançado quando o SHA-256 esperado difere do conteúdo atual da página —
    outro agente editou o arquivo entre a leitura e a escrita. A escrita é
    abortada (HTTP 409 na API); nunca sobrescreve silenciosamente.
    """


# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def ensure_dirs():
    """Criar brain/raw/, brain/wiki/, brain/wiki/index.md e brain/wiki/log.md."""
    config.ensure_dirs()


def _atomic_write(path: Path, content: str) -> None:
    """Escreve `content` em `path` de forma atômica.

    Cria um arquivo temporário no mesmo diretório e usa os.replace
    (rename), então um crash no meio nunca deixa o arquivo corrompido.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=path.name + ".", suffix=".tmp"
    )
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _safe_wiki_path(path: str) -> Path:
    """Resolve `path` dentro de brain/wiki/, rejeitando traversal/absolute.

    Lança ValueError se o caminho saísse da raiz da wiki (ex.: `../`,
    caminhos absolutos ou symlinks que escapam).
    """
    if not isinstance(path, str) or not path.strip():
        raise ValueError(f"Caminho inválido: {path!r}")
    pure = Path(path)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"Caminho inválido: {path!r}")
    wiki_root = config.get_wiki_dir().resolve()
    candidate = (wiki_root / pure).resolve()
    if candidate != wiki_root and wiki_root not in candidate.parents:
        raise ValueError(f"Caminho fora da wiki: {path!r}")
    return candidate


def _page_title(f: Path, text: str) -> str:
    """Título da página: frontmatter title, primeiro heading ou stem."""
    try:
        if text.startswith("---\n"):
            parts = text.split("---\n", 2)
            if len(parts) >= 2:
                frontmatter = yaml.safe_load(parts[1])
                if isinstance(frontmatter, dict) and frontmatter.get("title"):
                    return str(frontmatter["title"])
    except Exception:
        pass
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return f.stem


# ---------------------------------------------------------------------------
# slug
# ---------------------------------------------------------------------------

def slugify(text: str) -> str:
    """Converte um título em slug (lowercase, hífens, sem acentos)."""
    text = unidecode(text)
    text = re.sub(r"[^a-zA-Z0-9\s\-]", "", text)
    text = text.lower().strip()
    text = re.sub(r"[\s]+", "-", text)
    # Remover hífens múltiplos
    text = re.sub(r"-+", "-", text)
    return text


# ---------------------------------------------------------------------------
# Captura (brain/raw/)
# ---------------------------------------------------------------------------

def capture_note(content: str, title: str = "", tags: list = None) -> dict:
    """Capturar nota em brain/raw/ com frontmatter YAML.

    O id é UUID4 e o nome do arquivo é único (colisão no mesmo segundo
    ganha sufixo de UUID, nunca sobrescreve).
    """
    if tags is None:
        tags = []
    ensure_dirs()
    now = datetime.now(timezone.utc)
    slug = slugify(title) if title else slugify(content[:50])
    timestamp = now.strftime("%Y-%m-%d_%H%M%S")
    base = f"{timestamp}_{slug}"
    raw_dir = config.get_raw_dir()
    file_path = raw_dir / f"{base}.md"
    # Colisão de filename no mesmo segundo com mesmo slug: sufixo de UUID.
    while file_path.exists():
        file_path = raw_dir / f"{base}_{uuid.uuid4().hex[:8]}.md"

    metadata = {
        "id": str(uuid.uuid4()),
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

    _atomic_write(file_path, "\n".join(lines))

    return {
        "id": metadata["id"],
        "created_at": metadata["created_at"],
        "file_path": str(file_path),
        "source": metadata["source"],
        "tags": metadata["tags"],
    }


# ---------------------------------------------------------------------------
# Wiki (brain/wiki/)
# ---------------------------------------------------------------------------

def list_wiki_pages() -> list[dict]:
    """Listar páginas da wiki de forma recursiva.

    `index.md` e `log.md` não são páginas (spec R8).
    """
    ensure_dirs()
    pages = []
    wiki_dir = config.get_wiki_dir()
    if not wiki_dir.exists():
        return pages
    for f in sorted(wiki_dir.rglob("*.md")):
        if f.name in ("log.md", "index.md"):
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except Exception:
            continue
        rel = f.relative_to(wiki_dir).as_posix()
        metadata = {
            "path": rel,
            "created_at": datetime.fromtimestamp(f.stat().st_ctime).isoformat(),
            "title": _page_title(f, text),
        }
        pages.append(metadata)
    return pages


def read_wiki_page(path: str) -> dict:
    """Ler página wiki específica pelo seu slug/caminho."""
    ensure_dirs()
    try:
        file_path = _safe_wiki_path(path)
    except ValueError:
        return {"error": f"Invalid path: {path}"}
    if not file_path.exists():
        return {"error": f"Page not found: {path}"}
    content = file_path.read_text(encoding="utf-8")
    return {"path": path, "content": content}


def page_sha256(path: str) -> str | None:
    """SHA-256 do conteúdo atual da página (ou ``None`` se não existe)."""
    import hashlib

    ensure_dirs()
    try:
        file_path = _safe_wiki_path(path)
    except ValueError:
        return None
    if not file_path.exists():
        return None
    return hashlib.sha256(file_path.read_bytes()).hexdigest()


def update_wiki_page(
    path: str, content: str, summary: str = "", expected_sha256: str | None = None
) -> dict:
    """Criar/atualizar página wiki, registrar no log e regenerar index.md.

    Concorrência otimista (TASK-008): quando ``expected_sha256`` é
    informado e o arquivo atual já existe com um hash diferente, lança
    :class:`WikiConflictError` — a escrita é abortada, nunca sobrescreve
    silenciosamente. ``expected_sha256`` ``None`` (padrão) preserva a
    semântica anterior (cria/atualiza sem checagem).
    """
    ensure_dirs()
    try:
        file_path = _safe_wiki_path(path)
    except ValueError:
        return {"error": f"Invalid path: {path}"}
    file_path.parent.mkdir(parents=True, exist_ok=True)

    if expected_sha256 is not None and file_path.exists():
        import hashlib

        current = hashlib.sha256(file_path.read_bytes()).hexdigest()
        if current != expected_sha256:
            raise WikiConflictError(
                f"Conflito de edição em {path}: conteúdo mudou "
                f"({current[:12]} vs esperado {expected_sha256[:12]})"
            )

    _atomic_write(file_path, content)

    # Registrar no log (append-only)
    log_path = config.get_wiki_dir() / "log.md"
    now = datetime.now(timezone.utc)
    entry = f"- {now.isoformat()} - {summary} - {path}\n"
    with open(log_path, "a", encoding="utf-8") as lf:
        lf.write(entry)

    # Regenerar index.md (a wiki é derivada; PUT atualiza o índice)
    _atomic_write(config.get_wiki_dir() / "index.md", generate_index())

    return read_wiki_page(path)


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
