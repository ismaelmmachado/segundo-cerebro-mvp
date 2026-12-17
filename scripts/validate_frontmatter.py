"""Validador de frontmatter para o Segundo Cérebro.

## Propósito
Varre todas as notas `.md` do cofre e reporta quais têm frontmatter YAML
ausente ou incompleto, verificando se o campo `type` confere com a pasta
onde a nota está (conforme catálogo fixo de tipos em `GLOSSARY.md`).

## O que faz
- Extrai o frontmatter YAML de cada nota `.md` (exceto `Raw/`).
- Verifica se os campos obrigatórios estão presentes: `status`, `tags`, `type`, `date`, `project`.
- Verifica se o valor de `type` é consistente com a pasta onde a nota está localizada.
- Reporta problemas sem modificar nenhum arquivo.

## O que não faz
- Não modifica, move ou exclui nenhum arquivo do cofre.
- Não corrige frontmatter automaticamente; apenas reporta.
- Não valida arquivos dentro de `Raw/` (fonte bruta imutável).

## Exemplo de uso
```bash
python3 scripts/validate_frontmatter.py .
```

## Arquivos que lê
- Todas as notas `.md` no cofre (exceto `Raw/`).

## Arquivos que escreve
- Nenhum. Apenas imprime relatório no terminal.
"""

import os
import re


CAMPOS_OBRIGATORIOS = ["status", "tags", "type", "date", "project"]

# Mapeamento de pasta pai para o tipo esperado no frontmatter
PASTA_PARA_TYPE = {
    "Wiki/Concepts": "concept",
    "Wiki/Entities": "entity",
    "Wiki/MOCs": "moc",
    "Wiki/References": "reference",
    "Tasks": "task",
    "Daily": "daily",
    "Meetings": "meeting",
    "Decisions": "decision",
    "Personal": "personal",
    "Data/Receipts": "receipt",
    "Drafts": "draft",
    "Inbox": "capture",
    "Projects": "project",
}

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_yaml_simples(bloco: str) -> dict:
    """Faz parse simplificado de bloco YAML de frontmatter (chave: valor)."""
    dados: dict = {}
    for linha in bloco.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        if ":" in linha:
            chave, _, valor = linha.partition(":")
            chave = chave.strip()
            valor = valor.strip()
            # Remove aspas simples/duplas se houver
            if (valor.startswith('"') and valor.endswith('"')) or (
                valor.startswith("'") and valor.endswith("'")
            ):
                valor = valor[1:-1]
            dados[chave] = valor
    return dados


def extract_frontmatter(content: str) -> dict:
    """Extrai o frontmatter YAML de uma nota markdown.

    Retorna dicionário vazio se não houver frontmatter válido.
    """
    match = FRONTMATTER_RE.match(content)
    if not match:
        return {}
    return _parse_yaml_simples(match.group(1))


def check_frontmatter_fields(fm: dict) -> list[str]:
    """Retorna lista de campos obrigatórios faltando no frontmatter."""
    faltando: list[str] = []
    for campo in CAMPOS_OBRIGATORIOS:
        if campo not in fm or fm[campo] == "":
            faltando.append(campo)
    return faltando


def _tipo_esperado_para_pasta(caminho_rel: str) -> str | None:
    """Retorna o tipo esperado com base na pasta pai da nota."""
    partes = caminho_rel.replace("\\", "/").split("/")
    if len(partes) < 2:
        return None

    # Casos especiais de duas partes
    pai_dois_partes = f"{partes[0]}/{partes[1]}"
    if pai_dois_partes in PASTA_PARA_TYPE:
        return PASTA_PARA_TYPE[pai_dois_partes]

    # Casos de uma parte (raiz)
    pai_uma_parte = partes[0]
    if pai_uma_parte in PASTA_PARA_TYPE:
        return PASTA_PARA_TYPE[pai_uma_parte]

    # Projetos podem ter subpastas: Projects/{nome}/qualquer.md
    if partes[0] == "Projects" and len(partes) >= 3:
        return "project"

    return None


def check_type_consistency(caminho_rel: str, fm: dict) -> bool:
    """Retorna True se o tipo do frontmatter é inconsistente com a pasta.

    Retorna False se consistente ou se não é possível determinar o tipo esperado.
    """
    tipo_esperado = _tipo_esperado_para_pasta(caminho_rel)
    if tipo_esperado is None:
        return False

    tipo_atual = fm.get("type")
    if tipo_atual is None:
        return True  # Sem type é inconsistente

    return tipo_atual != tipo_esperado


def scan_notes(root: str) -> dict[str, dict]:
    """Varre todas as notas .md do cofre e reporta problemas de frontmatter.

    Retorna dicionário {caminho_relativo: {"faltando": [...], "tipo_inconsistente": bool}}.
    Ignora notas em Raw/.
    """
    resultado: dict[str, dict] = {}

    for dirpath, _dirs, files in os.walk(root):
        for nome_arquivo in files:
            if not nome_arquivo.endswith(".md"):
                continue
            caminho_completo = os.path.join(dirpath, nome_arquivo)
            caminho_rel = os.path.relpath(caminho_completo, root)

            # Ignorar Raw/ (fonte bruta imutável)
            partes_rel = caminho_rel.replace("\\", "/").split("/")
            if partes_rel[0] == "Raw":
                continue

            with open(caminho_completo, "r", encoding="utf-8") as f:
                content = f.read()

            fm = extract_frontmatter(content)
            problemas: dict = {}

            if not fm:
                problemas["sem_frontmatter"] = True
            else:
                faltando = check_frontmatter_fields(fm)
                if faltando:
                    problemas["faltando"] = faltando

                inconsistente = check_type_consistency(caminho_rel, fm)
                if inconsistente:
                    problemas["tipo_inconsistente"] = True

            if problemas:
                resultado[caminho_rel] = problemas

    return resultado


if __name__ == "__main__":
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else "."
    problemas = scan_notes(root)

    if not problemas:
        print("Todas as notas possuem frontmatter válido.")
    else:
        print("Problemas de frontmatter encontrados:")
        for nota, issue in problemas.items():
            if "sem_frontmatter" in issue:
                print(f"  {nota}: SEM FRONTMATTER")
            if "faltando" in issue:
                print(f"  {nota}: CAMPOS FALTANDO: {', '.join(issue['faltando'])}")
            if "tipo_inconsistente" in issue:
                print(f"  {nota}: TIPO INCONSISTENTE COM A PASTA")
