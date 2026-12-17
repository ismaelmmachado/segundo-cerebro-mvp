---
status: active
tags: [controle, readme, documento, agente, humano]
type: control
date: 2026-12-17
project: n/a
---

# Segundo Cérebro

Sistema pessoal de captura, processamento e compilação de conhecimento. Markdown é a fonte da verdade; todo índice é derivado e reconstruível a partir dos scripts em `scripts/`.

---

## Estrutura de Pastas

```
segundo-cerebro/
├── AGENTS.md               # Regras de comportamento dos agentes e roteamento do cofre
├── GLOSSARY.md             # Vocabulário compartilhado entre usuário e agentes
├── hot.md                  # Estado atual de foco ativo, prioridades e itens em aberto
├── index.md                # Índice principal do cofre (gerado automaticamente)
├── README.md               # Este documento
├── DOCUMENTACAO.md         # Padrões de documentação do cofre
├── Raw/                    # Fontes brutas e imutáveis (nunca editadas ou sobrescritas)
├── Inbox/                  # Captura rápida (notas soltas antes do roteamento)
├── Daily/                  # Diário (YYYY-MM-DD.md)
├── Meetings/               # Reuniões e transcrições
├── Personal/               # Contexto estável pessoal
├── Work/                   # Processos de trabalho
├── Projects/               # Projetos ativos (uma pasta por projeto)
├── Tasks/                  # Tarefas pessoais e de trabalho
├── Drafts/                 # Rascunhos de texto não finalizado
├── Decisions/              # Registros de decisões (ADRs)
├── Data/                   # Dados estruturados e referências
│   └── Receipts/           # Recibos e comprovantes
├── Wiki/                   # Compilação de conhecimento
│   ├── Concepts/           # Conceitos e modelos mentais
│   ├── Entities/           # Pessoas, ferramentas, empresas
│   ├── MOCs/               # Mapas de conteúdo temáticos
│   └── References/         # Referências externas como notas próprias
├── Archive/                # Conteúdo encerrado
├── scripts/                # Automações em Python
│   ├── gerar_index.py      # Gera index.md
│   ├── gerar_hot.py        # Gera hot.md
│   ├── roteador_inbox.py   # Sugere destino de notas em Inbox/
│   ├── lint_cofre.py       # Detecta órfãos, stubs e duplicidades
│   ├── validate_frontmatter.py  # Valida frontmatter obrigatório
│   ├── validate_wikilinks.py    # Valida wikilinks quebrados
│   └── README.md           # Documentação dos scripts
└── .agents/                # Regras e comportamento dos agentes
```

---

## Fluxo de Trabalho (Ingestão)

A ingestão segue a sequência obrigatória definida em `AGENTS.md`:

| Passo | Ação | Destino |
|-------|------|---------|
| 1 | Ler a fonte original | `Raw/` ou `Inbox/` ou `Meetings/` |
| 2 | Criar ou atualizar síntese consolidada | `Wiki/` ou `Projects/` |
| 3 | Propagar links e contexto | `Wiki/`, `Projects/`, `Decisions/`, `Work/` ou `Personal/` |
| 4 | Atualizar o índice | `index.md` (via `scripts/gerar_index.py`) |
| 5 | Manter fontes brutas imutáveis | `Raw/` nunca é editado ou sobrescrito |

### Roteamento de novas notas

O usuário define o destino de cada nota nova. O agente sugere, mas nunca decide.

Fluxo padrão:
1. Anote primeiro em `Inbox/` (tipo `capture`)
2. Defina o `type` no frontmatter conforme o catálogo em `GLOSSARY.md`
3. Use `python3 scripts/roteador_inbox.py .` para sugerir o destino
4. Mova a nota para a pasta destino após confirmação do usuário

---

## Scripts de Automação

Todos os scripts em `scripts/` leem o cofre e geram relatórios ou arquivos derivados. Nenhum modifica `Raw/`.

| Script | Comando | O que faz |
|--------|---------|-----------|
| `gerar_index.py` | `python3 scripts/gerar_index.py > index.md` | Regenera o índice principal |
| `gerar_hot.py` | `python3 scripts/gerar_hot.py > hot.md` | Regenera o foco ativo e prioridades |
| `roteador_inbox.py` | `python3 scripts/roteador_inbox.py .` | Sugere destino para notas em `Inbox/` |
| `lint_cofre.py` | `python3 scripts/lint_cofre.py .` | Detecta órfãos, stubs e duplicidades |
| `validate_frontmatter.py` | `python3 scripts/validate_frontmatter.py .` | Valida frontmatter obrigatório e tipo |
| `validate_wikilinks.py` | `python3 scripts/validate_wikilinks.py .` | Valida wikilinks quebrados |

### Antes de qualquer commit

```bash
python3 scripts/validate_wikilinks.py .
python3 scripts/validate_frontmatter.py .
python3 scripts/lint_cofre.py .
python3 scripts/gerar_index.py > index.md
```

---

## Frontmatter Obrigatório

Toda nota `.md` (exceto `Raw/`) deve ter frontmatter YAML:

```yaml
---
status: active          # active | draft | archived
tags: [exemplo]         # lista de strings
type: concept           # conforme catálogo em GLOSSARY.md
date: 2026-12-17        # YYYY-MM-DD
project: n/a            # nome do projeto ou n/a
---
```

### Campos adicionais recomendados para ingestão

| Campo | Uso | Exemplo |
|-------|-----|---------|
| `language` | Idioma original do conteúdo | `en`, `pt`, `es` |
| `original_language` | Na síntese traduzida, idioma da fonte | `en` |
| `source` | Wikilink para a nota de origem | colchetes duplos com caminho da nota (exemplo de sintaxe) |
| `source_url` | URL de origem (YouTube, site, etc.) | `https://...` |
| `content_type` | Tipo de mídia | `video`, `article`, `pdf` |
| `author` | Pessoa ou entidade autora | colchetes duplos com caminho da entidade (exemplo de sintaxe) |

> **Nota:** o parser dos scripts usa formato simplificado. Use `tags: ["tag1", "tag2"]` (lista inline) em vez de lista multilinha YAML.

---

## Wikilinks e Arquitetura de Informação

- Todo wikilink deve resolver para um arquivo `.md` existente.
  - Formato: colchetes duplos com caminho da nota e texto de exibição opcional, ex: `caminho/para/nota|Conceito`
  - Exemplo real neste cofre: `[[AGENTS.md|Roteamento do Cofre]]`
- Toda nota deve ter pelo menos um wikilink entrando ou saindo (evitar órfãos)
- Não deixe links quebrados. Rode `python3 scripts/validate_wikilinks.py .` regularmente
- Não duplique informação: use wikilinks para conectar em vez de copiar

---

## Status Atual

Implementado:

*   Estrutura de pastas e roteamento (`AGENTS.md`, `GLOSSARY.md`)
*   Catálogo fixo de tipos de nota (`Wiki/Concepts/catalogo-tipos-nota.md`)
*   Geradores automáticos de `index.md` e `hot.md`
*   Roteador do `Inbox/` (`scripts/roteador_inbox.py`)
*   Validadores de frontmatter, wikilinks e lint do cofre
*   Ingestão de transcrições do YouTube com síntese em português no `Wiki/`

Ainda não implementado (pendente):

*   Script de normalização automática de Web Clipper do Obsidian
*   Script de relatório de limpeza (arquivos vazios, nomes genéricos, sem frontmatter)
*   Script de tradução assistida para documentos em outras línguas

---

## Execução Rápida

```bash
# Clonar ou abrir o vault
cd /home/ismael/Documentos/segundo-cerebro

# Validar o estado do cofre
python3 scripts/validate_wikilinks.py .
python3 scripts/validate_frontmatter.py .
python3 scripts/lint_cofre.py .

# Regenerar índices
python3 scripts/gerar_index.py > index.md
python3 scripts/gerar_hot.py > hot.md

# Ver sugestões de roteamento do Inbox/
python3 scripts/roteador_inbox.py .
```

---

## Conexões

- [[AGENTS.md]] — regras e roteamento
- [[GLOSSARY.md]] — vocabulário compartilhado
- [[hot.md]] — foco ativo e prioridades
- [[index.md]] — índice principal
- [[DOCUMENTACAO.md]] — padrões de documentação
- [[scripts/README.md]] — documentação dos scripts