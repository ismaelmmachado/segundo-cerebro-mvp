---
status: active
tags: [controle, readme]
type: control
date: 2026-12-16
project: n/a
---

# Scripts

Pasta de automações em Python do Segundo Cérebro.

## Quando usar
- Scripts de ingestão, processamento e lint do cofre.
- Automações para gerar índices, verificar links quebrados ou exportar dados.
- Utilitários de manutenção da estrutura de pastas.

## Regras de preservação
- **Nunca altere arquivos em `Raw/`** a partir de scripts. `Raw/` é zona protegida e imutável.
- Scripts devem ler de `Raw/` como fonte apenas-leitura; gravar sínteses em `Wiki/`, `Projects/` ou `Data/`.
- Documente o propósito e o uso de cada script neste mesmo diretório ou em comentários no cabeçalho do arquivo.
- Mantenha backups antes de executar scripts que modifiquem múltiplos arquivos.