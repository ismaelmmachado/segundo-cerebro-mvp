"""Spike Fase 2 — avaliação de embedders e baseline textual em português.

Descartável por desenho: responde 'qual embedder + fusão devo adotar?'
Dados sintéticos em corpus/notas.json (15 notas, 14 consultas PT-BR).
Uso: python eval.py [modelo_id ...]
"""
import json
import math
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
DATA = json.loads((HERE / "corpus" / "notas.json").read_text(encoding="utf-8"))
NOTAS, CONSULTAS = DATA["notas"], DATA["consultas"]
K = 3


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", text)


def tokens(text: str) -> list[str]:
    return normalize(text).split()


def bm25_search(query: str, k: int) -> list[str]:
    docs = [tokens(f"{n['titulo']} {n['texto']}") for n in NOTAS]
    df = Counter()
    for d in docs:
        df.update(set(d))
    avg = sum(len(d) for d in docs) / len(docs)
    k1, b = 1.5, 0.75
    q = tokens(query)
    scores = []
    for i, d in enumerate(docs):
        tf, score = Counter(d), 0.0
        for t in q:
            if t in tf:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
        scores.append(score)
    return [NOTAS[i]["id"] for i, _ in sorted(enumerate(scores), key=lambda x: -x[1])[:k]]


def rrf(rankings: list[list[str]], k_const: int = 60) -> list[str]:
    scores = Counter()
    for ranking in rankings:
        for pos, doc_id in enumerate(ranking, start=1):
            scores[doc_id] += 1.0 / (k_const + pos)
    return [d for d, _ in scores.most_common()]


def evaluate(name: str, search_fn) -> dict:
    hits_reciprocal, hits_at_k = [], 0
    for c in CONSULTAS:
        ranking = search_fn(c["consulta"])
        top = ranking[:K]
        ranks = [ranking.index(e) + 1 for e in c["esperados"] if e in ranking]
        hits_reciprocal.append(1.0 / min(ranks) if ranks else 0.0)
        hits_at_k += 1 if any(e in top for e in c["esperados"]) else 0
    n = len(CONSULTAS)
    return {
        "sistema": name,
        "MRR@10": round(sum(hits_reciprocal) / n, 3),
        f"Hit@{K}": round(hits_at_k / n, 3),
        # dentro do top-10 mas fora do top-3 — fraco, mas não "falha"
        "ranks_4_a_10": [CONSULTAS[i]["consulta"] for i, v in enumerate(hits_reciprocal) if 0 < v < 1 / 3],
        "falhas": [CONSULTAS[i]["consulta"] for i, v in enumerate(hits_reciprocal) if v == 0],
    }


def vector_search_factory(model_id: str):
    from sentence_transformers import SentenceTransformer

    t0 = time.perf_counter()
    model = SentenceTransformer(model_id)
    load_s = time.perf_counter() - t0
    prefixes = {"intfloat/multilingual-e5-small": ("passage: ", "query: ")}
    doc_p, query_p = prefixes.get(model_id, ("", ""))
    text_of = lambda n: f"{doc_p}{n['titulo']}. {n['texto']}"
    emb = model.encode(
        [text_of(n) for n in NOTAS],
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    dim = int(emb.shape[1])

    def search(query: str, k: int = 10) -> list[str]:
        q = model.encode(
            [f"{query_p}{query}"], normalize_embeddings=True, show_progress_bar=False
        )
        sims = (emb @ q.T).flatten()
        order = sims.argsort()[::-1][:k]
        return [NOTAS[i]["id"] for i in order]

    search.load_s, search.dim = load_s, dim
    return search


def main() -> None:
    models = sys.argv[1:] or ["sentence-transformers/all-MiniLM-L6-v2"]
    results = [evaluate("BM25 (baseline)", lambda q: bm25_search(q, 10))]

    for model_id in models:
        print(f"\nCarregando {model_id} ...", flush=True)
        search = vector_search_factory(model_id)
        t0 = time.perf_counter()
        results.append(evaluate(f"vetorial:{model_id}", search))
        results.append(
            evaluate(
                f"híbrido-RRF:{model_id}",
                lambda q, s=search: rrf([bm25_search(q, 10), s(q)]),
            )
        )
        print(f"  dim={search.dim} carga={search.load_s:.1f}s total={time.perf_counter() - t0:.1f}s", flush=True)

    out = HERE / "results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        print(f"{r['sistema']:55} MRR@10={r['MRR@10']:.3f} Hit@{K}={r[f'Hit@{K}']:.3f}")
    print(f"\nDetalhes (incl. falhas) em {out.name}")
    for r in results:
        weak = r.get("ranks_4_a_10", [])
        if weak:
            print(f"  fracos (rank 4-10) de {r['sistema']}: {len(weak)}")
            for f in weak:
                print(f"    - {f}")
        if r["falhas"]:
            print(f"  falhas de {r['sistema']}: {len(r['falhas'])}")
            for f in r["falhas"]:
                print(f"    - {f}")


if __name__ == "__main__":
    main()
