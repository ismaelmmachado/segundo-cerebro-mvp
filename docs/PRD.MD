PRD: Segundo Cérebro & LLM-Wiki (Acesso via FastAPI + MCP)
1. Visão Geral e Objetivo do Produto

Construir um sistema pessoal de gestão de conhecimento self-hosted e gratuito, composto por dois núcleos integrados:

    Segundo Cérebro (Memória & Captura): Repositório centralizado para captura rápida de notas, ideias, referências e contexto episódico/semântico.

    LLM-Wiki (Conhecimento Compilado): Base de conhecimento viva em Markdown, mantida e interligada incrementalmente por LLMs a partir de fontes brutas (inspirada no padrão LLM Wiki de Andrej Karpathy), onde o conhecimento é sintetizado, conectado via [[wikilinks]] e auditado.

Todo o sistema deve ser acessível de forma desacoplada por duas interfaces principais:

    API REST (FastAPI): Para automações, scripts, webhooks, atalhos móveis e integrações externas.

    Servidor MCP (Model Context Protocol): Para uso nativo por agentes de IA e IDEs (Claude Desktop, Claude Code, Cursor, etc.).

A camada de inteligência deve ser conectada a um Roteador/Gateway de LLMs compatível com OpenAI (ex.: OmniRoute, LiteLLM ou Ollama local), permitindo uso de modelos gratuitos, modelos locais e fallback automático sem alterar o código da aplicação.
2. Princípios Arquiteturais

    Desacoplamento de Interfaces: A lógica de negócio (captura, busca, leitura e compilação da wiki) deve residir em uma camada de serviço (core/), compartilhada tanto pelas rotas do FastAPI quanto pelas ferramentas do MCP Server.

    Separação entre Fonte Bruta e Wiki Compilada:

        raw/ contém entradas originais/imutáveis (notas capturadas, artigos, transcrições, trechos).

        wiki/ contém páginas sintetizadas, limpas e interligadas por temas/conceitos, além de um índice mestre (wiki/index.md) e um log de alterações (wiki/log.md).

    Agnosticismo de Provedor de LLM: Toda chamada de LLM deve passar por variáveis de ambiente (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL), apontando por padrão para um roteador local/gratuito (ex.: OmniRoute/LiteLLM).

    Custo Zero & Portabilidade: Stack 100% open-source/gratuita, baseada em Python e arquivos Markdown legíveis (compatíveis com Obsidian/Git), evoluindo posteriormente para busca vetorial com PostgreSQL + pgvector.

    Segurança na Escrita: Operações de escrita na wiki devem usar gravação atômica (escrever em arquivo temporário e renomear) e registrar histórico para evitar corrupção em acessos simultâneos.

3. Escopo do MVP (Fase 1 — Implementação Imediata)

O objetivo do MVP é validar o ciclo completo: Capturar -> Compilar na Wiki -> Consultar/Atualizar via API e MCP, usando armazenamento em sistema de arquivos local (brain/) sem dependências pesadas de infraestrutura.
3.1. Estrutura de Diretórios Esperada
Plaintext

second-brain/
├── brain/                      # Dados persistentes (ignorados no git ou versionados à parte)
│   ├── raw/                    # Capturas brutas (ex: 2026-12-11_nota-ideia.md)
│   └── wiki/                   # Base compilada pela LLM
│       ├── index.md            # Índice mestre com resumo de todas as páginas
│       ├── log.md              # Histórico append-only de criações/atualizações
│       ├── conceitos/          # Páginas de conceitos/temas
│       └── projetos/           # Páginas de projetos/decisões
├── src/
│   ├── config.py               # Configurações e variáveis de ambiente (LLM router, paths)
│   ├── models.py               # Schemas Pydantic (CaptureRequest, WikiPage, CompileRequest, etc.)
│   ├── llm_client.py           # Cliente OpenAI-compatible apontando para OmniRoute/LiteLLM/Ollama
│   ├── core/
│   │   ├── storage.py          # Leitura/escrita atômica em Markdown, listagem e busca textual
│   │   └── wiki_engine.py      # Lógica de compilação incremental da LLM-Wiki e atualização de index/log
│   ├── api/
│   │   └── main.py             # Aplicação FastAPI
│   └── mcp_server/
│       └── server.py           # Servidor MCP (FastMCP / SDK oficial MCP)
├── .env.example
├── requirements.txt            # ou pyproject.toml
└── README.md                   # Instruções de execução e configuração do MCP

3.2. Requisitos Funcionais do MVP
RF01 — Captura Bruta (capture)

    Receber um conteúdo em texto/Markdown, título opcional, categoria/tags e origem (api, mcp, web, etc.).

    Salvar em brain/raw/YYYY-MM-DD_HHMMSS_<slug>.md com frontmatter YAML contendo metadados (id, created_at, source, tags, compiled: false).

RF02 — Compilação Incremental da LLM-Wiki (compile)

    Receber o caminho/ID de um item de raw/ (ou um texto direto) e consultar o brain/wiki/index.md atual.

    Enviar ao LLM (via llm_client.py) um prompt estruturado instruindo o modelo a:

        Decidir se deve criar uma nova página em wiki/ ou atualizar uma página existente listada no index.md.

        Gerar/atualizar o conteúdo em Markdown limpo, objetivo, citando a fonte de raw/ e criando conexões com outras páginas usando [[nome-da-pagina]].

        Retornar a atualização correspondente para o wiki/index.md.

    Persistir a página gerada de forma atômica, atualizar wiki/index.md, registrar a operação em wiki/log.md e marcar o item de raw/ como compiled: true.

RF03 — Consulta e Leitura da Wiki e Memórias (search & read)

    Permitir listar páginas da wiki (index.md e árvore de arquivos).

    Permitir ler o conteúdo completo de qualquer página da wiki pelo seu slug/caminho.

    Permitir busca textual (case-insensitive, por palavras-chave e tags) tanto em wiki/ quanto em raw/.

RF04 — Endpoints REST (FastAPI)

O servidor FastAPI (src/api/main.py) deve expor no mínimo:

    GET /health — Status do serviço e verificação de configuração.

    POST /capture — Cria um registro bruto em raw/ (com opção auto_compile: bool = False).

    POST /compile/{raw_id} — Dispara a compilação de um item de raw/ para a wiki/.

    GET /wiki — Retorna o índice (index.md) e a lista de páginas disponíveis.

    GET /wiki/{path:path} — Retorna o conteúdo e metadados de uma página específica da wiki.

    PUT /wiki/{path:path} — Permite edição/atualização direta de uma página da wiki (registrando no log.md).

    GET /search?q=... — Busca em wiki/ e raw/.

RF05 — Ferramentas MCP (Model Context Protocol)

O servidor MCP (src/mcp_server/server.py, utilizando FastMCP em modo stdio e/ou SSE) deve expor no mínimo:

    capture_note(content: str, title: str = "", tags: list[str] = [], auto_compile: bool = True) — Captura nota e opcionalmente já compila na wiki.

    compile_raw_item(raw_id: str) — Compila um item bruto pendente para a wiki.

    list_wiki_pages() — Lê o index.md para que o agente conheça toda a estrutura da wiki.

    read_wiki_page(path: str) — Lê uma página específica da wiki.

    update_wiki_page(path: str, content: str, summary: str) — Atualiza ou cria uma página na wiki diretamente pelo agente e registra no log.md.

    search_brain(query: str) — Pesquisa termos na wiki e nas notas brutas.

4. Requisitos Não-Funcionais do MVP

    Compatibilidade OpenAI: Usar o SDK oficial openai (AsyncOpenAI) configurado com base_url customizável para conectar nativamente a OmniRoute, LiteLLM, OpenRouter ou Ollama.

    Isolamento de Dependências: Código limpo, tipado (Python 3.11+, Type Hints, Pydantic v2) e fácil de rodar localmente sem Docker obrigatório no MVP (embora um Dockerfile simples seja bem-vindo).

    Testes Básicos: Incluir testes automatizados com pytest cobrindo armazenamento, busca e fluxo de compilação (com mock da resposta do LLM).

5. Roadmap Pós-MVP (Visão Macro para Continuidade)

Após a validação do MVP, o agente/desenvolvedor dará continuidade ao sistema nas seguintes fases:
Fase 2 — Banco Híbrido & Busca Semântica (PostgreSQL + pgvector)

    Adicionar docker-compose.yml com PostgreSQL + pgvector.

    Manter os arquivos Markdown de wiki/ como fonte legível da verdade (sincronizados com Git), mas indexar metadados, memórias rápidas e chunks da wiki no pgvector.

    Implementar busca híbrida (BM25/textual + similaridade vetorial) usando um modelo de embedding fixo (ex.: nomic-embed-text via Ollama).

Fase 3 — Roteamento Multi-Modelo & Resiliência (OmniRoute / LiteLLM)

    Configurar perfis de modelos no roteador:

        Modelo Rápido/Leve (Local ou Free Tier): Triagem de inbox, extração de tags e resumos curtos.

        Modelo de Raciocínio/Síntese: Compilação complexa da wiki, resolução de contradições entre fontes e refatoração de páginas extensas.

    Adicionar fila assíncrona leve (ex.: asyncio.Queue ou worker em background no FastAPI) para ingestão em lote de PDFs, artigos web e transcrições sem travar requisições.

Fase 4 — Auditoria e Manutenção Autônoma da Wiki ("Wiki Gardener")

    Criar rotina periódica (via endpoint ou agente MCP) para:

        Detectar links quebrados ([[pagina-inexistente]]) e páginas órfãs.

        Identificar páginas muito extensas e sugerir divisão em sub-páginas.

        Consolidar notas antigas de raw/ ainda não compiladas.

    Adicionar controle de concorrência otimista via etag / hash SHA-256 na edição de páginas para evitar sobrescrita quando múltiplos agentes atuarem em paralelo.

6. Instruções de Execução para o Agente Implementador

    Comece estritamente pela Fase 1 (MVP): Implemente toda a estrutura de diretórios, o core/, a API FastAPI, o servidor MCP, o .env.example e os testes com pytest.

    Garanta funcionamento imediato: Crie os arquivos iniciais brain/wiki/index.md e brain/wiki/log.md automaticamente na inicialização caso não existam.

    Documente no README.md: Inclua comandos claros para subir o FastAPI, rodar os testes e adicionar o servidor MCP no claude_desktop_config.json / configurações do Cursor.

    Ao concluir o MVP: Apresente um resumo do que foi criado, valide os testes e aguarde aprovação antes de iniciar a Fase 2.
