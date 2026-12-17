"""Gerador automático do hot.md para o Segundo Cérebro.

Analisa o estado atual do cofre (arquivos recentes, tickets pendentes,
estrutura de pastas) e gera o conteúdo do hot.md. Não modifica nenhum
arquivo além de retornar a string gerada.
"""

import os
import re
from datetime import datetime, timedelta


PASTAS_IGNORAR = {"Raw", ".git", ".obsidian", ".smart-env", ".agents", "scripts", "__pycache__"}
DIAS_RECENTES = 7


def _normalizar_caminho(caminho: str) -> str:
    return os.path.normpath(caminho).replace("\\", "/")


def _ignorar_caminho(caminho_rel: str) -> bool:
    partes = caminho_rel.split("/")
    for parte in partes:
        if parte in PASTAS_IGNORAR:
            return True
    return False


def arquivos_recentes(root: str, dias: int = DIAS_RECENTES) -> list[str]:
    """Retorna lista de arquivos .md modificados nos últimos N dias.

    Ignora Raw/ e pastas de sistema.
    """
    corte = datetime.now() - timedelta(days=dias)
    recentes: list[str] = []

    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in PASTAS_IGNORAR]

        for nome_arquivo in files:
            if not nome_arquivo.endswith(".md"):
                continue
            caminho_completo = os.path.join(dirpath, nome_arquivo)
            caminho_rel = _normalizar_caminho(
                os.path.relpath(caminho_completo, root)
            )

            if _ignorar_caminho(caminho_rel):
                continue

            mtime = datetime.fromtimestamp(os.path.getmtime(caminho_completo))
            if mtime >= corte:
                recentes.append(caminho_rel)

    return sorted(recentes)


def extrair_tickets_pendentes(root: str) -> list[dict]:
    """Extrai tickets pendentes do Data/backlog-melhorias.md.

    Procura por linhas que comecem com "## Ticket N —" e não tenham
    "CONCLUÍDO" na mesma linha.
    """
    backlog_path = os.path.join(root, "Data", "backlog-melhorias.md")
    if not os.path.isfile(backlog_path):
        return []

    tickets: list[dict] = []
    padrao = re.compile(r"^## Ticket (\d+) — (.+)$")

    with open(backlog_path, "r", encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            match = padrao.match(linha)
            if match:
                numero = match.group(1)
                titulo = match.group(2)
                if "CONCLUÍDO" not in linha:
                    tickets.append({"numero": numero, "titulo": titulo})

    return tickets


def _extrair_status_ticket(root: str, numero: str) -> str:
    """Extrai o status de um ticket do backlog."""
    backlog_path = os.path.join(root, "Data", "backlog-melhorias.md")
    if not os.path.isfile(backlog_path):
        return "desconhecido"

    with open(backlog_path, "r", encoding="utf-8") as f:
        linhas = f.readlines()

    i = 0
    while i < len(linhas):
        if f"Ticket {numero} —" in linhas[i]:
            # Ler próximas linhas até o próximo ticket ou fim da seção
            j = i + 1
            while j < len(linhas) and not linhas[j].startswith("## Ticket"):
                if "Status:" in linhas[j]:
                    status = linhas[j].split("Status:")[1].strip()
                    return status
                j += 1
        i += 1
    return "desconhecido"


def gerar_conteudo_hot(root: str = ".") -> str:
    """Gera o conteúdo do hot.md como string.

    Não escreve em nenhum arquivo. Apenas retorna o conteúdo gerado.
    """
    linhas: list[str] = []
    hoje = datetime.now().strftime("%Y-%m-%d")

    linhas.append("# Hot — Foco Ativo")
    linhas.append("")
    linhas.append(f"Última atualização: {hoje}")
    linhas.append("")

    # --- Foco ativo: arquivos modificados recentemente ---
    linhas.append("## Foco ativo")
    linhas.append("")
    recentes = arquivos_recentes(root, dias=DIAS_RECENTES)
    if recentes:
        for arquivo in recentes[:5]:
            linhas.append(f"- [ ] {arquivo} — contexto: [[{arquivo}]]")
    else:
        linhas.append("- [ ] Nenhum arquivo modificado recentemente")
    linhas.append("")

    # --- Prioridades imediatas: tickets pendentes ---
    linhas.append("## Prioridades imediatas")
    linhas.append("")
    tickets = extrair_tickets_pendentes(root)
    if tickets:
        for ticket in tickets[:5]:
            status = _extrair_status_ticket(root, ticket["numero"])
            linhas.append(
                f"- [ ] Ticket {ticket['numero']}: {ticket['titulo']} "
                f"(status: {status})"
            )
    else:
        linhas.append("- [ ] Nenhum ticket pendente encontrado")
    linhas.append("")

    # --- Itens em aberto: notas sem wikilink ou stubs ---
    linhas.append("## Itens em aberto")
    linhas.append("")
    linhas.append("- [ ] Revisar notas órfãs (sem links entrando) — contexto: [[scripts/lint_cofre.py]]")
    linhas.append("- [ ] Revisar stubs (notas vazias ou quase vazias) — contexto: [[scripts/lint_cofre.py]]")
    linhas.append("- [ ] Verificar frontmatter incompleto — contexto: [[scripts/validate_frontmatter.py]]")
    linhas.append("")

    # --- Feedback recente ---
    linhas.append("## Feedback recente (últimos 7 dias)")
    linhas.append("")
    linhas.append("- (nenhum registro automático — adicionar manualmente com data e frase)")
    linhas.append("")

    return "\n".join(linhas)


if __name__ == "__main__":
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "."
    conteudo = gerar_conteudo_hot(root)
    print(conteudo)
