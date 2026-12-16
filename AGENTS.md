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
- `Decisions/`: Registros de decisões.
- `Data/`: Dados estruturados/referências.
- `Wiki/Concepts/`: Conceitos e modelos mentais.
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
   a) Consultar o `index.md` e as páginas conectadas via `[[wikilinks]]`.
   b) Responder com base no cofre.
   c) Quando a consulta gerar sínteses ou descobertas duradouras, registrá-las na página adequada da wiki.

3. **Lint e Reflexão:**
   a) Verificar links quebrados, páginas órfãs, duplicidades, *stubs* (notas vazias), fontes não digeridas e contradições/desatualizações.

## Regras e Porquês
- **Links (`[[wikilinks]]`):** Obrigatórios para garantir a rede de conhecimento e evitar páginas órfãs.
- **Frontmatter:** Essencial para rastreabilidade, filtros (Dataview) e organização estruturada.
- **Segurança:** **Nunca** exclua arquivos, sobrescreva fontes brutas ou altere dados críticos sem **confirmação explícita** do usuário. Isso garante a integridade do sistema.

## Divulgação Progressiva
Em qualquer tarefa no cofre:
1. Consultar primeiro `hot.md` e depois `index.md`.
2. Abrir apenas as notas diretamente relevantes ao assunto da tarefa (não ler o cofre inteiro).
3. Não duplicar informações entre notas; usar `[[wikilinks]]` para conectar.
Veja a regra modular completa em `.agents/rules/hot-feedback.md`.
