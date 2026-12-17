"""Gerador automático do index.md para o Segundo Cérebro.

Escaneia a estrutura de pastas (exceto Raw/) e regenera o index.md
com links para todas as áreas e notas principais. Não modifica
nenhum outro arquivo além do index.md.
"""

import os


PASTAS_IGNORAR = {"Raw", ".git", ".obsidian", ".smart-env", ".agents", "scripts", "__pycache__"}

ARQUIVOS_CONTROLE = {"README.md"}

# Ordem de exibição das seções no index.md
ORDEM_SECOES = [
    "Conhecimento (Wiki)",
    "Áreas Ativas",
    "Fluxos e Infraestrutura",
    "Arquivo",
    "Outras",
]

MAPEAMENTO_SECAO = {
    "Wiki": "Conhecimento (Wiki)",
    "Personal": "Áreas Ativas",
    "Work": "Áreas Ativas",
    "Projects": "Áreas Ativas",
    "Decisions": "Áreas Ativas",
    "Data": "Áreas Ativas",
    "Inbox": "Fluxos e Infraestrutura",
    "Daily": "Fluxos e Infraestrutura",
    "Meetings": "Fluxos e Infraestrutura",
    "Archive": "Arquivo",
    "Raw": "Arquivo",  # não será exibido (ignorado), mas mapeado para completude
}


def ignorar_pasta(caminho_pasta: str) -> bool:
    """Retorna True se a pasta deve ser ignorada na geração do index.

    Verifica nomes exatos e prefixos (ex: Raw/sub também é ignorado).
    """
    partes = caminho_pasta.replace("\\", "/").split("/")
    for parte in partes:
        if parte in PASTAS_IGNORAR:
            return True
    return False


def _normalizar_caminho(caminho: str) -> str:
    """Normaliza caminho para comparação."""
    return os.path.normpath(caminho).replace("\\", "/")


def coletar_notas_por_pasta(root: str) -> dict[str, list[str]]:
    """Varre todas as notas .md (exceto Raw/) e agrupa por pasta relativa.

    Retorna dict {caminho_relativo_pasta: [nomes_de_arquivos_sem_README]}.
    """
    notas_por_pasta: dict[str, list[str]] = {}

    for dirpath, dirs, files in os.walk(root):
        # Modifica dirs in-place para não entrar em pastas ignoradas
        dirs[:] = [d for d in dirs if not ignorar_pasta(d)]

        notas_pasta: list[str] = []
        for nome_arquivo in files:
            if not nome_arquivo.endswith(".md"):
                continue
            if nome_arquivo in ARQUIVOS_CONTROLE:
                continue

            caminho_completo = os.path.join(dirpath, nome_arquivo)
            caminho_rel_pasta = _normalizar_caminho(
                os.path.relpath(dirpath, root)
            )
            if caminho_rel_pasta == ".":
                caminho_rel_pasta = "raiz"

            notas_pasta.append(nome_arquivo)

        if notas_pasta:
            chave = caminho_rel_pasta
            if chave in notas_por_pasta:
                notas_por_pasta[chave].extend(notas_pasta)
            else:
                notas_por_pasta[chave] = notas_pasta

    # Ordenar notas dentro de cada pasta
    for chave in notas_por_pasta:
        notas_por_pasta[chave].sort()

    return notas_por_pasta


def _nome_para_titulo(nome_arquivo: str) -> str:
    """Remove extensão .md e formata para exibição."""
    return nome_arquivo[:-3] if nome_arquivo.endswith(".md") else nome_arquivo


def _secao_para_pasta(caminho_rel_pasta: str) -> str:
    """Determina a seção do index.md para uma pasta."""
    partes = caminho_rel_pasta.split("/")
    primeira_parte = partes[0]

    if primeira_parte == "raiz":
        return "Áreas Ativas"

    return MAPEAMENTO_SECAO.get(primeira_parte, "Outras")


def gerar_conteudo_index(notas_por_pasta: dict[str, list[str]]) -> str:
    """Gera o conteúdo completo do index.md a partir das notas coletadas."""
    linhas: list[str] = []
    linhas.append("# Índice Principal")
    linhas.append("")
    linhas.append("Bem-vindo ao centro de operações do seu Segundo Cérebro.")
    linhas.append("")

    # Agrupar por seção, ignorando arquivos de controle (README.md)
    secoes: dict[str, list[tuple[str, str]]] = {}  # secao -> [(caminho_pasta, nota)]
    for caminho_rel_pasta, notas in notas_por_pasta.items():
        secao = _secao_para_pasta(caminho_rel_pasta)
        if secao not in secoes:
            secoes[secao] = []
        for nota in notas:
            if nota in ARQUIVOS_CONTROLE:
                continue
            secoes[secao].append((caminho_rel_pasta, nota))

    # Ordenar seções conforme ORDEM_SECOES
    secoes_ordenadas = sorted(
        secoes.items(), key=lambda item: ORDEM_SECOES.index(item[0])
        if item[0] in ORDEM_SECOES else 99
    )

    for secao, entradas in secoes_ordenadas:
        linhas.append(f"## {secao}")
        linhas.append("")

        # Agrupar entradas por pasta dentro da seção
        por_pasta: dict[str, list[str]] = {}
        for caminho_rel_pasta, nota in entradas:
            if caminho_rel_pasta not in por_pasta:
                por_pasta[caminho_rel_pasta] = []
            por_pasta[caminho_rel_pasta].append(nota)

        for pasta in sorted(por_pasta.keys()):
            notas_pasta = por_pasta[pasta]
            if pasta == "raiz":
                for nota in notas_pasta:
                    titulo = _nome_para_titulo(nota)
                    linhas.append(f"- [[{nota}|{titulo}]]")
            else:
                linhas.append(f"- [[{pasta}/|{pasta}]]")
                for nota in notas_pasta:
                    titulo = _nome_para_titulo(nota)
                    caminho_completo = f"{pasta}/{nota}"
                    linhas.append(f"  - [[{caminho_completo}|{titulo}]]")

        linhas.append("")

    return "\n".join(linhas)


def gerar_index(root: str = ".") -> str:
    """Gera o conteúdo do index.md e retorna como string.

    Não escreve em nenhum arquivo. Apenas retorna o conteúdo gerado.
    """
    notas_por_pasta = coletar_notas_por_pasta(root)
    return gerar_conteudo_index(notas_por_pasta)


if __name__ == "__main__":
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "."
    conteudo = gerar_index(root)
    print(conteudo)
