---
status: active
tags: [controle, regra]
type: control
date: 2026-12-16
project: n/a
---

# Regra: Raw/ imutável após ingestão

## Escopo
Pasta `Raw/` do Segundo Cérebro.

## Regra
Após um arquivo ser ingerido em `Raw/`, ele **não pode ser editado, sobrescrito, movido ou excluído** sem confirmação explícita do usuário. `Raw/` é a fonte original e deve permanecer intocável.

## Motivo
Garantir rastreabilidade e integridade: qualquer correção ou síntese deve ser feita nos arquivos derivados em `Wiki/`, `Projects/` ou `Decisions/`, nunca na fonte bruta.

## Exceção
Apenas a ingestão inicial (gravação do arquivo bruto pela primeira vez) é permitida.

## Conexões
- [[Raw/README]]
- [[AGENTS.md]]
- [[GLOSSARY]]