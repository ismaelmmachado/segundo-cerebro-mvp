"""Roteador do Inbox/ para o Segundo Cérebro.

Lê notas soltas em Inbox/ e sugere o destino final com base no
frontmatter (campo 'type' conforme catálogo fixo de tipos).
Não move nem modifica nenhum arquivo. Apenas reporta sugestões.
"""

import os
import re


# Catálogo fixo de tipos → pasta destino (conforme Wiki/Concepts/catalogo-tipos-nota.md)
TIPO_PARA_PASTA = {
    "concept": "Wiki/Concepts/",
    "entity": "Wiki/Entities/",
    "moc": "Wiki/MOCs/",
    "project": "Projects/{nome}/",
    "task": "Tasks/",
    "daily": "Daily/",
    "meeting": "Meetings/",
    "decision": "Decisions/",
    "personal": "Personal/",
    "reference": "Wiki/References/",
    "receipt": "Data/Receipts/",
    "draft": "Drafts/",
    "capture": "Inbox/",
    "raw": "Raw/",
}

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def extrair_frontmatter(content: str) -> dict:
    """Extrai o frontmatter YAML de uma nota markdown.

    Retorna dicionário vazio se não houver frontmatter válido.
    """
    match = FRONTMATTER_RE.match(content)
    if not match:
        return {}

    bloco = match.group(1)
    dados: dict = {}
    for linha in bloco.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        if ":" in linha:
            chave, _, valor = linha.partition(":")
            chave = chave.strip()
            valor = valor.strip()
            if (valor.startswith('"') and valor.endswith('"')) or (
                valor.startswith("'") and valor.endswith("'")
            ):
                valor = valor[1:-1]
            dados[chave] = valor
    return dados


def tipo_para_pasta_destino(tipo: str | None) -> str | None:
    """Retorna a pasta destino para um tipo de nota, ou None se desconhecido."""
    if tipo is None:
        return None
    return TIPO_PARA_PASTA.get(tipo)


def sugerir_destino(root: str, caminho_rel: str) -> dict:
    """Sugere o destino final para uma nota no Inbox/.

    Returns:
        dict com:
            - caminho_atual: caminho relativo da nota
            - tipo: tipo do frontmatter (ou None)
            - destino_sugerido: pasta destino (ou "pendente" se sem tipo)
            - precisa_confirmacao: True se o destino não for Inbox/
    """
    caminho_completo = os.path.join(root, caminho_rel)

    with open(caminho_completo, "r", encoding="utf-8") as f:
        content = f.read()

    fm = extrair_frontmatter(content)
    tipo = fm.get("type")

    destino = tipo_para_pasta_destino(tipo)

    if destino is None:
        destino_sugerido = "pendente"
    else:
        destino_sugerido = destino

    precisa_confirmacao = destino_sugerido != "Inbox/" and destino_sugerido != "pendente"

    return {
        "caminho_atual": caminho_rel,
        "tipo": tipo,
        "destino_sugerido": destino_sugerido,
        "precisa_confirmacao": precisa_confirmacao,
    }


def escanear_inbox(root: str = ".") -> list[dict]:
    """Escaneia a pasta Inbox/ e retorna sugestões de destino para cada nota.

    Returns:
        Lista de dicionários com sugestões, ordenada por nome do arquivo.
    """
    inbox_path = os.path.join(root, "Inbox")

    if not os.path.isdir(inbox_path):
        return []

    sugestoes: list[dict] = []

    for nome_arquivo in sorted(os.listdir(inbox_path)):
        if not nome_arquivo.endswith(".md"):
            continue
        caminho_completo = os.path.join(inbox_path, nome_arquivo)
        if not os.path.isfile(caminho_completo):
            continue

        caminho_rel = os.path.relpath(caminho_completo, root)
        sugestao = sugerir_destino(root, caminho_rel)
        sugestoes.append(sugestao)

    return sugestoes


if __name__ == "__main__":
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "."
    sugestoes = escanear_inbox(root)

    if not sugestoes:
        print("Nenhuma nota encontrada em Inbox/.")
    else:
        print("Sugestões de roteamento para Inbox/:")
        for s in sugestoes:
            tipo = s["tipo"] or "(sem tipo)"
            destino = s["destino_sugerido"]
            confirmacao = " (precisa confirmação)" if s["precisa_confirmacao"] else ""
            print(f"  {s['caminho_atual']} → {destino} [tipo: {tipo}]{confirmacao}")
