---
status: active
type: decision
date: 2026-12-16
project: n/a
tags: [decisao, automacao, python, cofre]
---

# Decisão: Implementar automações Python para o Segundo Cérebro

## Contexto
O cofre possui estrutura definida (AGENTS.md, GLOSSARY.md, catálogo de tipos, hot.md, index.md) mas falta automação para manter a integridade das notas. O usuário relatou dificuldades: não acha o que anotou, não sabe onde colocar notas específicas, risco de notas se perderem.

## Decisão
Implementar scripts Python de validação e manutenção do cofre, rodados localmente, que **apenas leem e reportam** (não modificam notas sem confirmação). O escopo inicial inclui:

1. Validador de wikilinks quebrados (exemplo: link sem arquivo destino correspondente)
2. Validador de frontmatter (status, tags, type, date, project conforme catálogo)
3. Lint do cofre (órfãos, stubs, duplicidades)
4. Gerador/atualizador automático do `index.md`
5. Roteador do `Inbox/` (sugerir destino conforme catálogo de tipos)
6. Gerador automático do `hot.md`

## Motivo
Manter o cofre funcional e estável, evitando notas perdidas ou no lugar errado, sem depender de memória manual.

## Consequências
- Positivo: detecção automática de problemas, índice sempre atualizado, roteamento guiado.
- Negativo: exige execução manual dos scripts (ou agendamento futuro), scripts precisam ser mantidos.

## Alternativas consideradas
- Fazer tudo manualmente: descartado, pois não escala e o usuário já relatou dificuldade.
- Usar plugins do Obsidian: descartado por enquanto, para manter o cofre independente de interface gráfica.

## Ligações
- [[AGENTS.md]]
- [[GLOSSARY]]
- [[Wiki/Concepts/catalogo-tipos-nota]]
- [[hot.md]]
- [[index.md]]
- [[Data/backlog-melhorias]]
