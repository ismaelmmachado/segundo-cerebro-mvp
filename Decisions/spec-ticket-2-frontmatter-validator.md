---
status: active
type: decision
date: 2026-12-16
project: n/a
tags: [spec, ticket-2, frontmatter, validacao, python]
---

# Spec: Ticket 2 — Validador de frontmatter

## Objetivo
Script Python que varre todas as notas `.md` do cofre e reporta quais têm frontmatter ausente ou incompleto, verificando se o campo `type` confere com a pasta onde a nota está (conforme catálogo de tipos).

## Contexto
O cofre usa frontmatter YAML no topo das notas com campos obrigatórios: `status`, `tags`, `type`, `date`, `project`. O catálogo fixo de tipos define qual `type` cada pasta deve ter. Este script garante rastreabilidade e organização.

## Entradas
- Raiz do cofre (executado a partir de `/home/ismael/Documentos/segundo-cerebro/`)
- Todas as notas `.md` (exceto `Raw/`, que é imutável e não deve ter frontmatter exigido)

## Saída
Relatório no terminal listando:
1. Notas sem frontmatter
2. Notas com frontmatter incompleto (campos faltando)
3. Notas com `type` inconsistente com a pasta (ex: nota em `Wiki/Concepts/` com `type: entity`)

## Não deve fazer
- Não modificar nem excluir nenhum arquivo
- Não validar notas dentro de `Raw/`
- Não criar pastas ou arquivos no cofre

## Critérios de aceite
- [ ] Script roda com `python3 scripts/validate_frontmatter.py .`
- [ ] Reporta notas sem frontmatter
- [ ] Reporta notas com campos obrigatórios faltando: `status`, `tags`, `type`, `date`, `project`
- [ ] Reporta inconsistência entre `type` do frontmatter e pasta destino (conforme catálogo em `Wiki/Concepts/catalogo-tipos-nota.md`)
- [ ] Ignora `Raw/`
- [ ] Não modifica nenhum arquivo do cofre

## Fluxo de implementação (TDD)
1. Criar `scripts/test_validate_frontmatter.py` com testes que falham
2. Criar `scripts/validate_frontmatter.py` fazendo os testes passarem
3. Rodar no cofre real para verificar
4. Commitar no Git

## Blocking edges
- Nenhum (pode ser implementado independente do Ticket 1)

## Ligações
- [[AGENTS.md]]
- [[GLOSSARY]]
- [[Wiki/Concepts/catalogo-tipos-nota]]
- [[Data/backlog-melhorias]]
- [[Decisions/melhorias-automacao-cofre]]
