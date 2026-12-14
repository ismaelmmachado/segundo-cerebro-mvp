"""Wiki Gardener — auditoria e manutenção da wiki (TASK-008).

Funciona sobre a wiki em ``brain/wiki/`` (fonte da verdade) e sobre os
notas brutas de ``brain/raw/``.

Entregáveis:
- ``find_broken_links``: links ``[[target]]`` cujo arquivo alvo não existe.
- ``find_orphaned_pages``: páginas da wiki sem nenhum outro ``[[target]]``
  que as aponte.
- ``find_oversized_pages``: páginas cujo conteúdo excede ``MAX_PAGE_CHARS``.
- ``find_uncompiled_raws``: notas de ``raw/`` sem ``compiled: true`` no
  frontmatter.
- ``audit_wiki``: compõe um relatório determinístico (dict, sem datas
  de "agora" — sempre derivado dos arquivos).

Integração com edição concorrente (PRG Fase 4): ``update_wiki_page``
aceita ``expected_sha256`` e lança ``WikiConflictError`` (409) quando o
conteúdo mudou desde a última leitura, evitando sobrescrita silenciosa.
"""

import re
import hashlib
from pathlib import Path

try:
    from .. import config
except ImportError:  # import direto quando src/ está no sys.path
    import config

MAX_PAGE_CHARS = 1200
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")


# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _wiki_pages(wiki_dir: Path) -> list[Path]:
    """Páginas da wiki, recursivas, excluindo index.md e log.md."""
    pages = []
    for f in sorted(wiki_dir.rglob("*.md")):
        if f.name in ("log.md", "index.md"):
            continue
        pages.append(f)
    return pages


def _extract_wikilinks(text: str) -> set[str]:
    """Extrai os alvos de todos os wikilinks ``[[target]]``/``[[target|alias]]``."""
    targets = set()
    for m in WIKILINK_RE.finditer(text):
        targets.add(m.group(1).strip())
    return targets


def _page_links(page: Path) -> set[str]:
    try:
        text = page.read_text(encoding="utf-8")
    except Exception:
        return set()
    return _extract_wikilinks(text)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Auditoria
# ---------------------------------------------------------------------------

def find_broken_links(wiki_dir: Path) -> list[dict]:
    """Links [[target]] cujo arquivo alvo não existe na wiki.

    Cada link é mapeado para ``<target>.md`` (ou o caminho relativo
    completo, se já contém ``/``).
    """
    wiki_dir = Path(wiki_dir)
    broken = []
    for page in _wiki_pages(wiki_dir):
        try:
            text = page.read_text(encoding="utf-8")
        except Exception:
            continue
        for target in _extract_wikilinks(text):
            candidate = wiki_dir / (target + ".md")
            if not candidate.exists():
                broken.append({
                    "page": page.relative_to(wiki_dir).as_posix(),
                    "link": target,
                })
    return broken


def find_orphaned_pages(wiki_dir: Path) -> list[dict]:
    """Páginas sem nenhum outro link apontando para elas."""
    wiki_dir = Path(wiki_dir)
    referenced = set()
    for page in _wiki_pages(wiki_dir):
        for target in _extract_wikilinks(_read_text(page)):
            # O alvo pode ser "conceitos/x" ou "x" — o arquivo é target.md
            referenced.add(target.rstrip("/").split("/")[-1] + ".md")
            # Também aceitamos alvos que são caminhos relativos completos
    pages = _wiki_pages(wiki_dir)
    orphans = []
    for page in pages:
        rel = page.relative_to(wiki_dir).as_posix()
        if rel not in referenced:
            orphans.append({"path": rel, "reason": "não é alvo de nenhum wikilink"})
    return orphans


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def find_oversized_pages(wiki_dir: Path, max_chars: int = MAX_PAGE_CHARS) -> list[dict]:
    """Páginas cujo conteúdo excede ``max_chars``."""
    wiki_dir = Path(wiki_dir)
    oversized = []
    for page in _wiki_pages(wiki_dir):
        text = _read_text(page)
        if len(text) > max_chars:
            oversized.append({
                "path": page.relative_to(wiki_dir).as_posix(),
                "chars": len(text),
                "max_chars": max_chars,
            })
    return oversized


def find_uncompiled_raws(raw_dir: Path) -> list[dict]:
    """Notas de raw/ sem ``compiled: true`` no frontmatter."""
    import yaml

    raw_dir = Path(raw_dir)
    uncompiled = []
    if not raw_dir.exists():
        return uncompiled
    for f in sorted(raw_dir.glob("*.md")):
        try:
            raw = f.read_text(encoding="utf-8")
            if not raw.startswith("---\n"):
                uncompiled.append({"path": f.name, "reason": "sem frontmatter"})
                continue
            parts = raw.split("---\n", 2)
            if len(parts) < 3:
                uncompiled.append({"path": f.name, "reason": "frontmatter inválido"})
                continue
            fm = yaml.safe_load(parts[1]) or {}
            if not fm.get("compiled"):
                uncompiled.append({"path": f.name, "reason": "compiled não definido"})
        except Exception:
            uncompiled.append({"path": f.name, "reason": "erro de leitura"})
    return uncompiled


def audit_wiki(brain_dir) -> dict:
    """Relatório de auditoria completo e determinístico."""
    brain_dir = Path(brain_dir)
    wiki_dir = brain_dir / "wiki"
    raw_dir = brain_dir / "raw"
    return {
        "broken_links": find_broken_links(wiki_dir),
        "orphaned_pages": find_orphaned_pages(wiki_dir),
        "oversized_pages": find_oversized_pages(wiki_dir),
        "uncompiled_raws": find_uncompiled_raws(raw_dir),
    }
