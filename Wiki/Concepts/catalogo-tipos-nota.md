---
status: active
tags: [catalogo, tipo, roteamento]
type: concept
date: 2026-12-16
project: n/a
---

# Catálogo Fixo de Tipos de Nota

Todo tipo de nota tem um destino fixo neste cofre. O destino é decidido pelo usuário no momento da criação.

## Tabela de roteamento

| Tipo de nota | Pasta destino | Frontmatter `type` | Uso típico |
|--------------|---------------|--------------------|------------|
| Conceito | `Wiki/Concepts/` | `concept` | Ideias, definições, modelos mentais |
| Entidade | `Wiki/Entities/` | `entity` | Pessoas, ferramentas, empresas |
| Mapa de Conteúdo | `Wiki/MOCs/` | `moc` | Índices temáticos que conectam notas |
| Projeto | `Projects/{nome}/` | `project` | Projeto ativo com notas próprias |
| Tarefa | `Tasks/` | `task` | Tarefa pessoal ou de trabalho, com ou sem projeto |
| Diário | `Daily/` | `daily` | Registro diário (`YYYY-MM-DD.md`) |
| Reunião | `Meetings/` | `meeting` | Transcrições e atas de reunião |
| Decisão | `Decisions/` | `decision` | ADRs e registros de decisões |
| Pessoal | `Personal/` | `personal` | Contexto sobre o usuário (nome, profissão, etc.) |
| Referência | `Wiki/References/` | `reference` | Referência externa como nota própria |
| Recibo | `Data/Receipts/` | `receipt` | Recibo ou comprovante |
| Rascunho | `Drafts/` | `draft` | Rascunho de texto não finalizado |
| Captura | `Inbox/` | `capture` | Nota solta a ser roteada depois |
| Fonte Bruta | `Raw/` | `raw` | Fonte original, imutável |

## Regras

1. O **usuário define** onde cada nota nova fica. O agente pode sugerir, mas não decide.
2. Toda nota deve ter frontmatter com `type` correspondente ao catálogo.
3. Toda nota deve ser conectada por pelo menos um `[[GLOSSARY|wikilink]]` para evitar páginas órfãs.
4. `Raw/` é imutável: nunca editar ou sobrescrever após a ingestão inicial.

## Conexões

- [[GLOSSARY]]
- [[AGENTS.md]]
- [[hot.md]]
- [[index.md]]
