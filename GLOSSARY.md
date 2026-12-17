---
status: active
tags: [controle, vocabulário]
type: control
date: 2026-12-16
project: n/a
---

# Glossário do Segundo Cérebro

Vocabulário compartilhado entre o usuário e os agentes de IA que operam neste cofre.

## Conceitos principais

- **Segundo Cérebro:** O sistema de notas deste repositório (`/home/ismael/Documentos/segundo-cerebro/`), usado para captura, processamento e compilação de conhecimento.
- **Nota:** Qualquer arquivo `.md` dentro do cofre.
- **Wikilink:** Link no formato `[[GLOSSARY|caminho/para/nota]]` que conecta notas entre si. Obrigatório para evitar páginas órfãs.
- **Frontmatter:** Bloco YAML no topo de uma nota (entre `---`) com metadados como `status`, `tags`, `type`, `date`, `project`.

## Rotas e pastas

- **`Raw/`:** Fontes brutas e imutáveis. Nunca editadas ou sobrescritas após a ingestão inicial.
- **`Inbox/`:** Captura rápida. Notas soltas que entram no cofre antes de serem roteadas para o destino final. O usuário define o destino final.
- **`Personal/`:** Informações sobre o usuário (nome, profissão, preferências e dados que mudam ao longo do tempo sobre a própria pessoa).
- **`Wiki/`:** Compilação de conhecimento. Contém `Concepts/`, `Entities/` e `MOCs/`.
- **`Projects/`:** Projetos ativos, uma pasta por projeto.
- **`Daily/`:** Diário (`YYYY-MM-DD.md`).
- **`Meetings/`:** Reuniões e transcrições.
- **`Decisions/`:** Registros de decisões (ADRs).
- **`Data/`:** Dados estruturados e referências.
- **`Archive/`:** Conteúdo encerrado.

## Arquivos de controle

- **`AGENTS.md`:** Regras de comportamento dos agentes e roteamento do cofre. Ponto de entrada para qualquer agente de IA.
- **`hot.md`:** Estado atual de foco ativo, prioridades imediatas e itens em aberto. Lido após `AGENTS.md` por agentes.
- **`index.md`:** Índice principal do cofre. Lido após `hot.md` por agentes.
- **`GLOSSARY.md`:** Este arquivo. Vocabulário compartilhado.

## Catálogo fixo de tipos de nota

Todo tipo de nota tem um destino fixo no cofre:

| Tipo | Destino | Descrição |
|------|---------|-----------|
| `concept` | `Wiki/Concepts/` | Ideias, modelos mentais, definições |
| `entity` | `Wiki/Entities/` | Pessoas, ferramentas, empresas |
| `moc` | `Wiki/MOCs/` | Mapas de conteúdo temáticos |
| `project` | `Projects/{nome}/` | Projeto ativo |
| `task` | `Tasks/` | Tarefa pessoal ou de trabalho, com ou sem projeto |
| `daily` | `Daily/` | Diário diário (`YYYY-MM-DD.md`) |
| `meeting` | `Meetings/` | Reuniões e transcrições |
| `decision` | `Decisions/` | Registros de decisões (ADRs) |
| `personal` | `Personal/` | Contexto estável sobre o usuário |
| `reference` | `Wiki/References/` | Referência externa como nota própria |
| `receipt` | `Data/Receipts/` | Recibo ou comprovante |
| `draft` | `Drafts/` | Rascunho de texto não finalizado |
| `capture` | `Inbox/` | Captura rápida, a ser roteada depois |
| `raw` | `Raw/` | Fonte bruta, imutável |

## Princípios de operação

- **Divulgação progressiva:** O agente lê primeiro `AGENTS.md`, depois `hot.md`, depois `index.md`, e abre apenas notas relevantes ao assunto.
- **O usuário define o destino:** Quando uma nova nota é criada, o usuário (não o agente) decide onde ela fica.
- **Feedback do usuário:** Reclamações, validações e elogios são registrados com data e frase exata na nota do assunto correspondente.
- **Raw/ imutável:** Fontes brutas nunca são editadas ou sobrescritas.
- **Confirmação explícita:** Ações destrutivas exigem confirmação do usuário.
