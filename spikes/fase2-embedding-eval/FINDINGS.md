# Spike Fase 2 — Avaliação de embeddings (PT-BR)

**Pergunta:** qual embedder adotar para a busca semântica da Fase 2, dado que o
corpus é pessoal e predominantemente em português?
**Método:** corpus sintético `corpus/notas.json` (15 notas, 14 consultas PT-BR
com `esperados`). Métricas: **MRR@10** e **Hit@3**. Reproduzível:
`python eval.py sentence-transformers/all-MiniLM-L6-v2 intfloat/multilingual-e5-small BAAI/bge-m3`.

## Resultados (medidos neste ambiente, CPU)

| Sistema | dim | MRR@10 | Hit@3 | Carga+eval |
|---|---|---|---|---|
| BM25 (baseline, sem modelo) | — | 0.952 | 1.000 | ~0s |
| vetorial `all-MiniLM-L6-v2` | 384 | 0.750 | 0.929 | 0.9s + 0.2s |
| híbrido-RRF `all-MiniLM-L6-v2` | 384 | 0.866 | 0.929 | — |
| vetorial `multilingual-e5-small` | 384 | **1.000** | **1.000** | 2.8s + 0.3s |
| híbrido-RRF `multilingual-e5-small` | 384 | 1.000 | 1.000 | — |
| vetorial `BAAI/bge-m3` | 1024 | 1.000 | 1.000 | 2.6s + 2.1s |
| híbrido-RRF `BAAI/bge-m3` | 1024 | 1.000 | 1.000 | — |

## Leitura crítica (não comemorar o 1.000)

1. **O corpus sintético é fácil demais.** Notas curtas, consultas quase
   paráfrases, vocabulário compartilhado. BM25 sem modelo já faz 0.952 —
   o teto está perto e 1.000 aqui **não** prova superioridade em notas reais.
2. **O sinal real é o fracasso do monolíngue em inglês.** `all-MiniLM-L6-v2`
   perde a consulta *"trocar de provedor de IA sem mudar o código"* mesmo no
   híbrido (rank 4–10). Para PT-BR, modelo monolíngue EN está fora.
3. **e5-small vs bge-m3 empatam na qualidade.** bge-m3 custa 2.7× dims,
   ~7× o tempo de eval e modelo ~2 GB vs ~450 MB. Sem ganho medido, o
   critério de desempate é custo operacional: **e5-small vence**.
4. **e5 exige prefixos `passage:`/`query:`** — esquecê-los degrada tudo em
   silêncio. Isso é parte do contrato do embedder, não detalhe.
5. **nomic-embed-text (decisão anterior) não foi testado**: não há Ollama
   neste ambiente. Ele continua candidato, mas entra como *challenger*:
   só substitui e5-small se vencer neste mesmo harness com notas reais.

## Decisão proposta (revisando os tickets 01/02/05)

- **Embedder canônico: `intfloat/multilingual-e5-small`** (384 dim,
  local via sentence-transformers; Ollama é opcional, não pré-requisito).
- **Um modelo por índice**: trocar o modelo = apagar e reindexar tudo.
  Anti-padrão anterior (fallback Ollama 768 + ST 384 na mesma coluna) fica
  **proibido**: coluna `vector(384)`, e cada chunk guarda `embedding_model`.
- **Híbrido = top-K FTS + top-K vetorial, fusão por RRF** (não "50/50").
- **Critério de aceite da Fase 2**: com 10–20 notas *reais* do usuário,
  MRR@10 do híbrido ≥ baseline textual e Hit@3 ≥ 0.8. Se o textual empatar,
  a Fase 2 entrega só a infraestrutura de índice + FTS melhorado — sem
  fingir ganho semântico que não se mediu.
- **Testes usam fake embedder determinístico** (hashing vectors), nunca
  modelo real nem Ollama.

## Limites honestos

- 15 notas sintéticas ≠ notas reais; reavaliar com corpus real antes do
  corte definitivo.
- Latências medidas em CPU deste ambiente (12 cores); modelo carregado
  em memória no processo da API — aceitável para uso pessoal.
- Sem Docker/Ollama aqui: `docker-compose` e o caminho Ollama ficam para
  a implementação, atrás da mesma interface.
