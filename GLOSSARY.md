# Glossário — Segundo Cérebro

## Captura
Entrada de texto/Markdown recebida pelo sistema, com título opcional, categoria/tags e origem. Salvada em `brain/raw/` como arquivo Markdown com frontmatter YAML.

## Nota bruta
Arquivo individual em `brain/raw/` nomeado com timestamp e slug (ex: `2026-12-11_143022_nota-ideia.md`). Contém frontmatter YAML com `id`, `created_at`, `source`, `tags`.

## Página wiki
Arquivo Markdown em `brain/wiki/` escrito diretamente pelo usuário (não gerado automaticamente pelo LLM no MVP). Nomeado por slug. Pode ser lida, criada ou atualizada via API.

## Índice wiki
`brain/wiki/index.md`. Lista gerada automaticamente a partir dos arquivos existentes em `brain/wiki/`.

## Log wiki
`brain/wiki/log.md`. Histórico append-only de criações e atualizações de páginas wiki.

## Roteador de LLM
Provedor compatível com OpenAI (OmniRoute, LiteLLM, Ollama, OpenRouter) acessível via variáveis de ambiente `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`.

## Servidor MCP
Interface do Model Context Protocol para agentes de IA e IDEs. Adiado para pós-MVP.

## Compilação incremental
Processo de síntese LLM que transforma notas de `brain/raw/` em páginas de `brain/wiki/`, atualizando índice e log. Adiado para pós-MVP.

## Busca textual
Consulta case-insensitive por palavras-chave e tags em `brain/raw/` e `brain/wiki/`.