"""Linter do cofre: detecta órfãos, stubs e duplicidades.

## Propósito
Varre todas as notas `.md` do cofre (exceto `Raw/`) e reporta três classes de
problemas de qualidade: notas órfãs, stubs e duplicidades de conteúdo.

## O que faz
- Detecta notas órfãs: sem wikilinks entrando E sem wikilinks saindo.
- Detecta stubs: notas com 5 ou menos palavras no corpo (após remover frontmatter e títulos).
- Detecta duplicidades: pares de notas com conteúdo normalizado idêntico.
- Reporta problemas sem modificar nenhum arquivo.

## O que não faz
- Não modifica, move ou exclui nenhum arquivo do cofre.
- Não corrige problemas automaticamente; apenas reporta.
- Não analisa arquivos dentro de `Raw/` (fonte bruta imutável).

## Exemplo de uso
```bash
python3 scripts/lint_cofre.py .
```

## Arquivos que lê
- Todas as notas `.md` no cofre (exceto `Raw/`).

## Arquivos que escreve
- Nenhum. Apenas imprime relatório no terminal.
"""

import os
import re
from collections import defaultdict


WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")

# Notas de controle que podem ser órfãs por natureza (não precisam de links entrando)
NOTAS_CONTROLE = {
    "AGENTS.md",
    "index.md",
    "hot.md",
    "README.md",
    "GLOSSARY.md",
}

# Limite de palavras para considerar uma nota como stub (apenas título ou quase vazio)
LIMITE_STUB_PALAVRAS = 5


def _extrair_wikilinks(content: str) -> list[str]:
    """Extrai destinos de wikilinks de um conteúdo markdown."""
    links = []
    for match in WIKILINK_RE.finditer(content):
        destino = match.group(1).split("|")[0].strip()
        if destino:
            links.append(destino)
    return links


def _normalizar_caminho(caminho: str) -> str:
    """Normaliza caminho para comparação (remove ./, barras duplicas, etc.)."""
    return os.path.normpath(caminho).replace("\\", "/")


def _resolver_link(root: str, note_dir: str, link_destino: str) -> str | None:
    """Tenta resolver um wikilink para um caminho relativo de nota existente."""
    # Relativo à pasta da nota
    candidato = os.path.join(note_dir, link_destino)
    real = _arquivo_existe(candidato)
    if real is not None:
        return _normalizar_caminho(os.path.relpath(real, root))

    # Relativo à raiz
    candidato = os.path.join(root, link_destino)
    real = _arquivo_existe(candidato)
    if real is not None:
        return _normalizar_caminho(os.path.relpath(real, root))

    return None


def _arquivo_existe(caminho: str) -> str | None:
    """Retorna o caminho real do arquivo .md, ou None se não existir."""
    if os.path.isfile(caminho):
        return caminho
    if os.path.isfile(caminho + ".md"):
        return caminho + ".md"
    return None


def _eh_arquivo_controle(caminho_rel: str) -> bool:
    """Verifica se é um arquivo de controle que pode ser órfão."""
    nome = os.path.basename(caminho_rel)
    return nome in NOTAS_CONTROLE


def _coletar_notas_e_links(root: str):
    """Varre todas as notas e retorna:
    - dict {caminho_rel: conteudo}
    - dict {caminho_rel_alvo: set(caminhos_rel_que_apontam_para_ele)}
    - dict {caminho_rel_origem: set(caminhos_rel_para_os_quais_aponta)}
    """
    notas: dict[str, str] = {}
    links_entrando: dict[str, set[str]] = defaultdict(set)
    links_saindo: dict[str, set[str]] = defaultdict(set)

    for dirpath, _dirs, files in os.walk(root):
        for nome_arquivo in files:
            if not nome_arquivo.endswith(".md"):
                continue
            caminho_completo = os.path.join(dirpath, nome_arquivo)
            caminho_rel = _normalizar_caminho(
                os.path.relpath(caminho_completo, root)
            )

            # Ignorar Raw/
            partes = caminho_rel.split("/")
            if partes[0] == "Raw":
                continue

            with open(caminho_completo, "r", encoding="utf-8") as f:
                content = f.read()

            notas[caminho_rel] = content

            # Extrair links de saída desta nota
            links_saida = _extrair_wikilinks(content)
            note_dir = os.path.dirname(caminho_completo)

            for link in links_saida:
                alvo = _resolver_link(root, note_dir, link)
                if alvo is not None:
                    links_entrando[alvo].add(caminho_rel)
                    links_saindo[caminho_rel].add(alvo)

    return notas, links_entrando, links_saindo


def encontrar_notas_orfas(root: str) -> list[str]:
    """Retorna notas órfãs: sem links entrando E sem links saindo.

    Uma nota que aponta para outra participa da rede, mesmo que ninguém
    ainda aponte para ela. Ignora notas de controle e Raw/.
    """
    notas, links_entrando, links_saindo = _coletar_notas_e_links(root)
    orfas: list[str] = []

    for caminho_rel in notas:
        if _eh_arquivo_controle(caminho_rel):
            continue
        tem_entrada = caminho_rel in links_entrando and links_entrando[caminho_rel]
        tem_saida = caminho_rel in links_saindo and links_saindo[caminho_rel]
        if not tem_entrada and not tem_saida:
            orfas.append(caminho_rel)

    return sorted(orfas)


def _contar_palavras_corpo(content: str) -> int:
    """Conta palavras do corpo da nota (remove frontmatter e títulos)."""
    # Remove frontmatter
    corpo = re.sub(r"^---\s*\n.*?\n---\s*\n", "", content, flags=re.DOTALL)
    # Remove títulos markdown
    corpo = re.sub(r"^#{1,6}\s+.*$", "", corpo, flags=re.MULTILINE)
    # Remove links wikilink
    corpo = re.sub(r"\[\[([^\]]+)\]\]", r"\1", corpo)
    palavras = corpo.split()
    return len(palavras)


def encontrar_stubs(root: str) -> list[str]:
    """Retorna notas consideradas stubs (vazias ou com muito pouco conteúdo).

    Ignora Raw/.
    """
    notas, _, _ = _coletar_notas_e_links(root)
    stubs: list[str] = []

    for caminho_rel, content in notas.items():
        palavras = _contar_palavras_corpo(content)
        if palavras <= LIMITE_STUB_PALAVRAS:
            stubs.append(caminho_rel)

    return sorted(stubs)


def encontrar_duplicidades(root: str) -> list[tuple[str, str]]:
    """Retorna pares de notas com conteúdo normalizado idêntico.

    Ignora Raw/.
    """
    notas, _, _ = _coletar_notas_e_links(root)
    grupos: dict[str, list[str]] = defaultdict(list)

    for caminho_rel, content in notas.items():
        # Normalizar: remover frontmatter, espaços extras, lower case
        corpo = re.sub(r"^---\s*\n.*?\n---\s*\n", "", content, flags=re.DOTALL)
        corpo_normalizado = re.sub(r"\s+", " ", corpo.strip().lower())
        grupos[corpo_normalizado].append(caminho_rel)

    duplicidades: list[tuple[str, str]] = []
    for grupo in grupos.values():
        if len(grupo) > 1:
            # Gerar pares únicos
            for i in range(len(grupo)):
                for j in range(i + 1, len(grupo)):
                    duplicidades.append((grupo[i], grupo[j]))

    return sorted(duplicidades)


def scan_cofre(root: str) -> dict:
    """Executa todas as verificações e retorna dicionário com resultados.

    Returns:
        {
            "orfas": [...],
            "stubs": [...],
            "duplicidades": [(a, b), ...]
        }
    """
    return {
        "orfas": encontrar_notas_orfas(root),
        "stubs": encontrar_stubs(root),
        "duplicidades": encontrar_duplicidades(root),
    }


if __name__ == "__main__":
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "."
    resultado = scan_cofre(root)

    if not any(resultado.values()):
        print("Nenhum problema de lint encontrado.")
    else:
        if resultado["orfas"]:
            print("Notas órfãs (sem links entrando):")
            for nota in resultado["orfas"]:
                print(f"  {nota}")
        if resultado["stubs"]:
            print("Stubs (notas vazias ou quase vazias):")
            for nota in resultado["stubs"]:
                print(f"  {nota}")
        if resultado["duplicidades"]:
            print("Duplicidades (conteúdo idêntico):")
            for a, b in resultado["duplicidades"]:
                print(f"  {a} <-> {b}")
