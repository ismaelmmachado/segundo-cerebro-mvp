---
status: active
tags: [controle, regra]
type: control
date: 2026-12-16
project: n/a
---

# Regra: Divulgação Progressiva e Registro de Feedback

## Consulta prévia
Antes de qualquer ação no cofre, o agente deve:
1. Ler `hot.md` na raiz para entender o foco ativo e prioridades.
2. Ler `index.md` para localizar notas relevantes.
3. Abrir apenas as notas diretamente relacionadas ao assunto da tarefa (divulgação progressiva). Não ler o cofre inteiro.

## Registro de feedback do usuário
Quando o usuário fizer uma reclamação, validação ou elogio sobre um assunto:
1. Abrir (ou criar, se não existir) a nota do assunto correspondente.
2. Adicionar uma entrada com **data** e a **frase/observação exata** do usuário.
3. Classificar como:
   - **Contexto pontual:** informação isolada, não gera mudança de comportamento.
   - **Regra recorrente:** se o mesmo padrão se repetir (3+ vezes ou impacto alto), promover para uma regra explícita na nota ou em `.agents/rules/`.

## Zonas protegidas
- `Raw/` é imutável: nunca editar ou sobrescrever fontes brutas.
- Confirmação explícita do usuário é obrigatória para ações destrutivas (exclusão ou sobrescrita de dados críticos).
- Não criar pasta paralela `Cérebro/`.

## Conexões
- [[hot.md]]
- [[index.md]]
- [[AGENTS.md]]
- [[GLOSSARY]]
