---
status: active
tags: [controle, regra]
type: control
date: 2026-12-16
project: n/a
---

# Regra: scripts preservam zonas protegidas

## Escopo
Pasta `scripts/` e interação com pastas protegidas do cofre (`Raw/`, `.agents/rules/`, `AGENTS.md`, `index.md`).

## Regra
Scripts de automação (Python) devem:
- Ler `Raw/` apenas como fonte somente-leitura. Nunca gravar, alterar ou excluir arquivos em `Raw/`.
- Não modificar `AGENTS.md`, `index.md` ou `.agents/rules/` sem confirmação explícita do usuário.
- Gravar saídas, sínteses e dados processados em `Wiki/`, `Projects/`, `Data/` ou `Decisions/`, nunca em pastas protegidas.

## Motivo
Preservar a integridade do roteamento do cofre e a imutabilidade de fontes brutas. Scripts automatizados não devem contornar as regras de segurança definidas em `AGENTS.md`.

## Conexões
- [[AGENTS.md]]
- [[index.md]]
- [[scripts/README]]