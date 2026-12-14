"""PROTÓTIPO (descartável): aceite da Fase 2 com corpus real do repo.

Pergunta: o híbrido (BM25+vetor RRF) supera o BM25 puro com e5-small
nas consultas reais derivadas de docs/PRD.MD, usando o código de
produção (InMemorySearchIndex + SentenceTransformerEmbedder)?

Uso: python spikes/fase2-real-corpus/eval_real.py
Saída: results-real.json + tabela no stdout. Métricas: MRR@10, Hit@3.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.core.search_index import (  # noqa: E402
    InMemorySearchIndex,
    SentenceTransformerEmbedder,
)

QUERIES = [
    ("guardar eventos datados versus fatos gerais atemporais", "wiki/memoria-episodica-semantica"),
    ("base viva em Markdown interligada por wikilinks mantida por modelos", "wiki/llm-wiki-wikilinks"),
    ("acesso desacoplado por API REST e servidor MCP para agentes", "wiki/interfaces-fastapi-mcp"),
    ("trocar de provedor de IA sem mudar código via variáveis de ambiente", "wiki/roteador-llm-agnostico"),
    ("lógica compartilhada numa camada de serviço única para as duas interfaces", "wiki/desacoplamento-core"),
    ("separar entradas imutáveis brutas de páginas sintetizadas compiladas", "wiki/separacao-raw-wiki"),
    ("stack gratuita open-source portável compatível com Obsidian e Git", "wiki/custo-zero-portabilidade"),
    ("nunca deixar arquivo pela metade: temporário e renomear atomicamente", "wiki/escrita-atomica-concorrencia"),
    ("validar ciclo capturar compilar consultar sem infraestrutura pesada", "wiki/escopo-mvp-fase1"),
    ("busca híbrida BM25 com similaridade vetorial no Postgres", "wiki/busca-hibrida-pgvector"),
    ("modelos leves para triagem e fila para ingestão em lote sem travar", "wiki/roteamento-multimodelo"),
    ("detectar links quebrados páginas órfãs e consolidar notas antigas", "wiki/wiki-gardener"),
]

def metrics(rankings):
    rr, hits = [], 0
    for (_, expected), ranking in zip(QUERIES, rankings):
        rank = ranking.index(expected) + 1 if expected in ranking else None
        rr.append(1.0 / rank if rank else 0.0)
        hits += 1 if rank and rank <= 3 else 0
    n = len(QUERIES)
    return {"MRR@10": round(sum(rr) / n, 3), "Hit@3": round(hits / n, 3)}


def main():
    brain = ROOT / "brain"
    stems = {Path(e).name for _, e in QUERIES}
    missing = [s for s in sorted(stems) if not (brain / "wiki" / f"{s}.md").exists()]
    if missing:
        raise SystemExit(f"Corpus real incompleto, faltam: {missing}")

    t0 = time.perf_counter()
    embedder = SentenceTransformerEmbedder()
    index = InMemorySearchIndex(embedder)
    # Warm-up: primeiro encode carrega o modelo.
    embedder.embed_query("warmup")
    load_s = time.perf_counter() - t0

    # Indexa SOMENTE o corpus real (não o sintético do spike anterior).
    from src.core.search_index import _parse_markdown_file
    for subdir, stype in (("raw", "raw"), ("wiki", "wiki")):
        for path in sorted((brain / subdir).glob("*.md")):
            if path.name == "log.md":
                continue
            doc = _parse_markdown_file(path, stype)
            index.index_document(doc["source_type"], doc["source_path"],
                                 doc["title"], doc["content"], doc["tags"])

    results = {}
    detail = []
    for mode in ("bm25", "vector", "hybrid"):
        rankings = []
        for q, expected in QUERIES:
            hits = index.search(q, mode=mode, limit=10)
            rankings.append([f"{h.source_type}/{Path(h.source_path).stem}" for h in hits])
        m = metrics(rankings)
        results[mode] = m
        detail.append({"mode": mode, **m,
                       "rankings": {q: r for (q, _), r in zip(QUERIES, rankings)}})
        print(f"{mode:8s} MRR@10={m['MRR@10']:.3f} Hit@3={m['Hit@3']:.3f}")

    accept = results["hybrid"]["MRR@10"] >= results["bm25"]["MRR@10"] and results["hybrid"]["Hit@3"] >= 0.8
    out = {"model": embedder.model_name, "load_s": round(load_s, 1),
           "docs": index.document_count, "metrics": results,
           "acceptance_criterion_met": accept, "detail": detail}
    (ROOT / "spikes/fase2-real-corpus/results-real.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\ncarga={load_s:.1f}s docs={index.document_count}")
    print("CRITÉRIO (híbrido MRR >= BM25 e Hit@3 >= 0.8):", "ATENDIDO" if accept else "NÃO ATENDIDO")
    print("Detalhes: spikes/fase2-real-corpus/results-real.json")


if __name__ == "__main__":
    main()
