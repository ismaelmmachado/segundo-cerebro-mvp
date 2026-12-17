---
status: active
tags: [controle, roteamento, agente]
type: control
date: 2026-12-16
project: n/a
---

# Esquema e Roteamento do Cofre

Este arquivo define as normas, rotas e fluxos de trabalho deste Segundo Cérebro.

## Tabela de Roteamento
- `Raw/`: Fontes brutas (imutáveis). Proibida edição/sobrescrita.
- `Inbox/`: Captura rápida.
- `Daily/`: Diário (`YYYY-MM-DD.md`).
- `Meetings/`: Reuniões e transcrições.
- `Personal/`: Contexto estável pessoal.
- `Work/`: Processos de trabalho.
- `Projects/{projeto}/`: Estrutura ativa por projeto.
- `Tasks/`: Tarefas pessoais e de trabalho (com ou sem projeto).
- `Drafts/`: Rascunhos de texto não finalizados.
- `Decisions/`: Registros de decisões.
- `Data/`: Dados estruturados e referências.
- `Data/Receipts/`: Recibos e comprovantes.
- `Wiki/Concepts/`: Conceitos e modelos mentais.
- `Wiki/References/`: Referências externas como notas próprias.
- `Wiki/Entities/`: Pessoas, ferramentas, empresas.
- `Wiki/MOCs/`: Mapas de conteúdo.
- `Archive/`: Conteúdo encerrado.
- `.agents/rules/`: Regras de comportamento dos agentes.
- `scripts/`: Automações (Python).

## Fluxos de Trabalho
1. **Ingestão (Sequência Obrigatória):**
   a) Ler a fonte original em `Raw/` ou a captura em `Inbox/` ou `Meetings/`.
   b) Criar ou atualizar a síntese consolidada na `Wiki/` ou `Projects/`.
   c) Propagar links e contexto para as páginas correlatas (`Wiki/`, `Projects/`, `Decisions/`, `Work/` ou `Personal/`).
   d) Atualizar o `index.md`.
   e) Manter fontes brutas em `Raw/` imutáveis (nunca editadas ou sobrescritas).

2. **Consulta:**
   a) Consultar o `index.md` e as páginas conectadas via `[[GLOSSARY|wikilinks]]`.
   b) Responder com base no cofre.
   c) Quando a consulta gerar sínteses ou descobertas duradouras, registrá-las na página adequada da wiki.

3. **Lint e Reflexão:**
   a) Verificar links quebrados, páginas órfãs, duplicidades, *stubs* (notas vazias), fontes não digeridas e contradições/desatualizações.

## Regras e Porquês
- **Links (`[[GLOSSARY|wikilinks]]`):** Obrigatórios para garantir a rede de conhecimento e evitar páginas órfãs.
- **Frontmatter:** Essencial para rastreabilidade, filtros (Dataview) e organização estruturada.
- **Segurança:** **Nunca** exclua arquivos, sobrescreva fontes brutas ou altere dados críticos sem **confirmação explícita** do usuário. Isso garante a integridade do sistema.

## Divulgação Progressiva
Em qualquer tarefa no cofre:
1. Consultar primeiro `AGENTS.md`, depois `hot.md` e depois `index.md`.
2. Abrir apenas as notas diretamente relevantes ao assunto da tarefa (não ler o cofre inteiro).
3. Não duplicar informações entre notas; usar `[[GLOSSARY|wikilinks]]` para conectar.
Veja a regra modular completa em `.agents/rules/hot-feedback.md`.

## Roteamento de Novas Notas
- O **usuário define** onde cada nota nova fica. O agente pode sugerir, mas nunca decide o destino.
- O fluxo padrão de captura é: anote primeiro no `Inbox/` (nota solta, tipo `capture`), depois o usuário ou o agente roteia para o destino final conforme o catálogo de tipos.
- Exceção: tarefas ligadas a um projeto específico ficam dentro de `Projects/{nome}/`, não em `Tasks/`.
- Consulte `GLOSSARY.md` e `Wiki/Concepts/catalogo-tipos-nota.md` para o catálogo fixo de tipos de nota e seus destinos.

## Dados do Usuário (Personal/)
- Informações sobre o usuário (nome, profissão, preferências e dados que mudam ao longo do tempo sobre a própria pessoa) ficam em `Personal/`.
- O agente deve manter essas notas atualizadas quando o usuário fornecer novas informações.

## Leitura por Agentes de IA
Qualquer agente de IA que iniciar a leitura deste cofre deve seguir esta sequência:
1. `AGENTS.md` — normas e roteamento
2. `hot.md` — foco ativo e prioridades
3. `index.md` — índice principal e links para áreas
4. Abrir apenas notas relevantes ao assunto em questão

## Leitura do Vocabulário
Consulte `GLOSSARY.md` para o vocabulário compartilhado entre usuário e agentes.
