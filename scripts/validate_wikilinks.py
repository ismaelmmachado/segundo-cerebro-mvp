"""Validador de wikilinks quebrados para o Segundo Cérebro.

## Propósito
Varre todas as notas `.md` do cofre e reporta wikilinks `[[caminho]]` que não
resolvem para um arquivo `.md` existente.

## O que faz
- Extrai todos os destinos de wikilinks de cada nota `.md` (exceto `Raw/`).
- Resolve links tanto relativos à pasta da nota quanto relativos à raiz do cofre.
- Reporta quais links estão quebrados, sem modificar nenhum arquivo.

## O que não faz
- Não modifica, move ou exclui nenhum arquivo do cofre.
- Não corrige links automaticamente; apenas reporta.
- Não valida arquivos dentro de `Raw/` (fonte bruta imutável).

## Exemplo de uso
```bash
python3 scripts/validate_wikilinks.py .
```

## Arquivos que lê
- Todas as notas `.md` no cofre (exceto `Raw/`).

## Arquivos que escreve
- Nenhum. Apenas imprime relatório no terminal.
"""

import os
import re


WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")


def find_wikilinks(content: str) -> list[str]:
    """Extrai todos os destinos de wikilinks de um conteúdo markdown.

    Suporta [[caminho]] e [[caminho|texto de exibição]].
    Retorna apenas a parte do caminho (antes do pipe, se houver).
    """
    links: list[str] = []
    for match in WIKILINK_RE.finditer(content):
        raw = match.group(1).strip()
        # Remove o texto de exibição após o pipe, se houver
        destino = raw.split("|")[0].strip()
        if destino:
            links.append(destino)
    return links


def _resolve_link(root: str, note_path: str, link_destino: str) -> str | None:
    """Tenta resolver o caminho do link relativo à nota ou à raiz.

    Retorna o caminho absoluto se encontrar o arquivo .md, senão None.
    """
    note_dir = os.path.dirname(os.path.join(root, note_path))

    # Tenta relativo à pasta da nota
    candidato = os.path.join(note_dir, link_destino)
    if _is_existing_md(candidato):
        return candidato

    # Tenta relativo à raiz do cofre
    candidato = os.path.join(root, link_destino)
    if _is_existing_md(candidato):
        return candidato

    return None


def _is_existing_md(caminho: str) -> bool:
    """Verifica se o caminho existe como arquivo .md (com ou sem extensão)."""
    if os.path.isfile(caminho):
        return True
    if os.path.isfile(caminho + ".md"):
        return True
    return False


def check_broken_links(root: str, note_path: str) -> list[str]:
    """Verifica se todos os wikilinks de uma nota apontam para arquivos .md existentes.

    Args:
        root: Caminho raiz do cofre.
        note_path: Caminho relativo da nota dentro da raiz.

    Returns:
        Lista de destinos de wikilinks que estão quebrados.
    """
    full_note_path = os.path.join(root, note_path)

    # Não validar links dentro de Raw/ (fonte bruta imutável)
    if os.path.normpath(note_path).startswith("Raw" + os.sep) or note_path == "Raw":
        return []

    if not os.path.isfile(full_note_path):
        return []

    with open(full_note_path, "r", encoding="utf-8") as f:
        content = f.read()

    links = find_wikilinks(content)
    broken: list[str] = []

    for link in links:
        if _resolve_link(root, note_path, link) is None:
            broken.append(link)

    return broken


def scan_all_broken_links(root: str) -> dict[str, list[str]]:
    """Varre todas as notas .md do cofre e retorna links quebrados por nota.

    Retorna um dicionário {caminho_relativo_nota: [links_quebrados]}.
    """
    resultado: dict[str, list[str]] = {}

    for dirpath, _dirs, files in os.walk(root):
        for nome_arquivo in files:
            if not nome_arquivo.endswith(".md"):
                continue
            caminho_completo = os.path.join(dirpath, nome_arquivo)
            caminho_rel = os.path.relpath(caminho_completo, root)
            quebrados = check_broken_links(root, caminho_rel)
            if quebrados:
                resultado[caminho_rel] = quebrados

    return resultado


if __name__ == "__main__":
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "."
    quebrados = scan_all_broken_links(root)

    if not quebrados:
        print("Nenhum wikilink quebrado encontrado.")
    else:
        print("Wikilinks quebrados:")
        for nota, links in quebrados.items():
            for link in links:
                print(f"  {nota} -> [[{link}]]")
