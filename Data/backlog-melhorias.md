---
status: active
type: backlog
date: 2026-12-16
project: n/a
tags: [backlog, tickets, python, automacao]
---

# Backlog: Melhorias de Automação do Cofre

Tickets pendentes para implementação futura. Cada ticket é independente e pode ser trabalhado sozinho.

## Ticket 1 — Validador de wikilinks quebrados
**Prioridade:** Alta  
**Blocking edges:** Nenhum (pode ser o primeiro)  
**Entrada:** Raiz do cofre  
**Saída:** Lista de links `[[caminho]]` que não têm arquivo `.md` correspondente  
**Critério de aceite:** Script Python rodado na raiz reporta todos os links quebrados sem modificar nenhum arquivo  

## Ticket 2 — Validador de frontmatter
**Prioridade:** Alta  
**Blocking edges:** Nenhum  
**Entrada:** Todas as notas `.md` do cofre  
**Saída:** Relatório de notas com frontmatter ausente ou incompleto (status, tags, type, date, project)  
**Critério de aceite:** Script verifica se o `type` do frontmatter confere com a pasta onde a nota está (conforme catálogo de tipos)  

## Ticket 3 — Lint do cofre (órfãos, stubs, duplicidades)
**Prioridade:** Média  
**Blocking edges:** Ticket 1 (precisa saber se links existem antes de avaliar órfãos)  
**Entrada:** Todas as notas `.md`  
**Saída:** Notas órfãs (sem wikilink entrando), stubs (quase vazias), possíveis duplicidades  
**Critério de aceite:** Relatório claro com caminho de cada problema encontrado  

## Ticket 4 — Gerador automático do `index.md`
**Prioridade:** Média  
**Blocking edges:** Nenhum  
**Entrada:** Estrutura de pastas do cofre  
**Saída:** `index.md` atualizado com links para todas as áreas e notas principais  
**Critério de aceite:** `index.md` reflete a estrutura real de pastas e notas  

## Ticket 5 — Roteador do `Inbox/`
**Prioridade:** Baixa  
**Blocking edges:** Ticket 2 (precisa do catálogo de tipos validado)  
**Entrada:** Notas em `Inbox/`  
**Saída:** Sugestão de destino final para cada nota (ou movimentação, se confirmado)  
**Critério de aceite:** Não move arquivos sem confirmação explícita do usuário  

## Ticket 6 — Gerador automático do `hot.md`
**Prioridade:** Baixa  
**Blocking edges:** Nenhum  
**Entrada:** Datas de modificação dos arquivos do cofre  
**Saída:** `hot.md` atualizado com foco ativo, prioridades e itens em aberto  
**Critério de aceite:** `hot.md` resume o estado atual sem sobrescrever notas existentes  

## Regras gerais
- Todos os scripts rodam localmente em Python.
- Nenhum script modifica ou exclui notas sem confirmação explícita do usuário.
- `Raw/` nunca é tocado pelos scripts (somente leitura).
- Cada ticket segue TDD: teste que falha primeiro, depois código mínimo.

## Ligações
- [[Decisions/melhorias-automacao-cofre]]
- [[AGENTS.md]]
- [[GLOSSARY]]
- [[Wiki/Concepts/catalogo-tipos-nota]]
