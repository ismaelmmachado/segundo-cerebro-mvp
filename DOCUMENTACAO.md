---
status: active
tags: [controle, padroes, documento, agente, humano]
type: control
date: 2026-12-16
project: n/a
---

# Padrões de Documentação — Segundo Cérebro

Este documento define os padrões de documentação para todo o cofre, visando clareza tanto para leitura humana quanto para consumo por agentes de IA.

## 1. Princípios fundamentais

| Para humanos | Para agentes de IA |
|-------------|-------------------|
| Narrativa clara, contexto, "por quê" | Estrutura previsível, metadados, frontmatter |
| Exemplos visuais, fluxos passo a passo | Wikilinks funcionais, caminhos resolvíveis |
| Tom conversacional, índice navegável | Campos obrigatórios, tipos consistentes, sem stubs |
| Atualização manual deliberada | Validação automática via scripts em `scripts/` |

**Regra de ouro:** se um humano consegue entender lendo, e um agente consegue extrair via script, a documentação está adequada.

## 2. Frontmatter obrigatório

Toda nota `.md` no cofre (exceto `Raw/`) deve ter frontmatter YAML com os seguintes campos:

| Campo | Obrigatório | Valores esperados | Uso |
|-------|------------|-------------------|-----|
| `status` | Sim | `active`, `draft`, `archived` | Estado da nota |
| `tags` | Sim | Lista de strings | Filtros, Dataview, agrupamento |
| `type` | Sim | Conforme catálogo em `GLOSSARY.md` | Classificação da nota |
| `date` | Sim | `YYYY-MM-DD` | Data de criação/atualização |
| `project` | Sim | Nome do projeto ou `n/a` | Projeto ao qual pertence |

Exemplo mínimo:

```yaml
---
status: active
tags: [conceito, exemplo]
type: concept
date: 2026-12-16
project: n/a
---
```

## 3. Catálogo fixo de tipos de nota

O catálogo completo está em `Wiki/Concepts/catalogo-tipos-nota.md`. Cada tipo tem uma pasta destino fixa e um valor de `type` correspondente. O usuário define o destino; o agente sugere mas não decide.

## 4. README.md de pasta — template padrão

Toda pasta do cofre deve conter um `README.md` com as seguintes seções:

```markdown
---
status: active
tags: [controle, readme]
type: <conforme-o-catalogo>
date: YYYY-MM-DD
project: n/a
---

# <Nome da Pasta>

## Propósito
Uma frase sobre o que esta pasta armazena.

## Quando usar
- Caso 1
- Caso 2

## Fluxo / Roteamento
1. Passo
2. Passo

## Conexões
- [[index.md]]
- [[Wiki/MOCs/Mapas de Conteúdo]]
```

## 5. Wikilinks e arquitetura de informação

- Todo wikilink deve resolver para um arquivo `.md` existente.
- Toda nota deve ter pelo menos um wikilink entrando ou saindo (evitar órfãos).
- Use texto de exibição descritivo: `[[AGENTS.md|Roteamento do Cofre]]`.
- Não deixe links quebrados. Rode `python3 scripts/validate_wikilinks.py .` regularmente.

## 6. Scripts Python — documentação

Cada script em `scripts/` deve ter:

1. **Docstring de módulo:** propósito em uma linha, o que faz e o que não faz, exemplo de uso, arquivos que lê/escreve.
2. **Comentários inline:** apenas para lógica não óbvia.
3. **Testes correspondentes:** um arquivo de teste para cada script.
4. **Entrada no `scripts/README.md`:** lista de scripts e para que servem.

Nenhum script deve gravar, alterar ou excluir arquivos em `Raw/`.

## 7. Checklist de qualidade de documentação

Antes de considerar uma nota ou documentação "pronta":

- [ ] Tem frontmatter completo (`status`, `tags`, `type`, `date`, `project`)
- [ ] `type` confere com a pasta (conforme `GLOSSARY.md`)
- [ ] Pelo menos um `[[GLOSSARY|wikilink]]` entrando ou saindo
- [ ] Nenhum wikilink quebrado
- [ ] Corpo com mais de 5 palavras (não é stub)
- [ ] Título descritivo (não placeholders como "Título do Conceito")
- [ ] Se for pasta nova, tem `README.md` com propósito e conexões
- [ ] Se for script, tem teste correspondente e docstring de módulo

## 8. Scripts de validação

Execute antes de qualquer commit:

| Script | Comando | O que verifica |
|--------|---------|----------------|
| `lint_cofre.py` | `python3 scripts/lint_cofre.py .` | Órfãos, stubs, duplicidades |
| `validate_wikilinks.py` | `python3 scripts/validate_wikilinks.py .` | Wikilinks quebrados |
| `validate_frontmatter.py` | `python3 scripts/validate_frontmatter.py .` | Frontmatter completo e tipo consistente |

## 9. Manutenção

- Atualize `index.md` quando criar pastas ou notas importantes.
- Atualize `hot.md` quando mudar o foco ativo.
- Revise `AGENTS.md` e `GLOSSARY.md` periodicamente.
- Não duplique informação: use `[[GLOSSARY|wikilink]]` para conectar em vez de copiar.

## Conexões

- [[AGENTS.md]]
- [[GLOSSARY.md]]
- [[hot.md]]
- [[index.md]]
- [[Wiki/Concepts/catalogo-tipos-nota]]