"""Is plain full-text search good enough? Measured on WANDS, a public dataset by Wayfair: 42,994 real products,
480 real queries, 233,448 relevance judgements made by people (MIT licence, github.com/wayfair/WANDS).

Usage: uv run python -m benchmarks.search_quality WANDS/dataset [MODEL_FOLDER]

MODEL_FOLDER is optional and holds an embedding model to compare with: model_quantized.onnx and tokenizer.json from
huggingface.co/Xenova/all-MiniLM-L6-v2. It needs: uv run --with onnxruntime,"tokenizers<0.23",numpy python -m ...
"""

import csv
import math
import os
import sys
import tempfile
import time
from collections import Counter, defaultdict

from priceblind.catalog import Catalog

GAIN = {"Exact": 1.0, "Partial": 0.5, "Irrelevant": 0.0}
csv.field_size_limit(10**9)


def read(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def ndcg(ids, labels, k=10):
    """1.0 when the best products come first, 0 when nothing relevant is in the first ten."""

    def dcg(gains):
        return sum(gain / math.log2(rank + 2) for rank, gain in enumerate(gains[:k]))

    ideal = dcg(sorted(labels.values(), reverse=True))
    return dcg([labels.get(i, 0) for i in ids]) / ideal if ideal else None


def evaluate(name, search, queries, labels):
    scores, hits, times = [], [], []
    for query in queries:
        started = time.time()
        ids = search(query["query"])
        times.append(time.time() - started)
        judged = labels[query["query_id"]]
        scores.append(ndcg(ids, judged))
        if max(judged.values()) == 1:
            hits.append(any(judged.get(i) == 1 for i in ids[:5]))
    scores = [score for score in scores if score is not None]
    print(
        f"{name:12} ndcg@10 {sum(scores) / len(scores):.3f}"
        f"   an exact product in the first five {sum(hits) / len(hits):.1%}"
        f"   median {sorted(times)[len(times) // 2] * 1000:.0f} ms"
    )


def vector_search(folder, products):
    import numpy
    import onnxruntime
    from tokenizers import Tokenizer

    session = onnxruntime.InferenceSession(os.path.join(folder, "model_quantized.onnx"))
    tokenizer = Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))
    tokenizer.enable_truncation(128)
    tokenizer.enable_padding()

    def embed(texts):
        encoded = tokenizer.encode_batch(texts)
        ids, mask = (numpy.array([getattr(e, key) for e in encoded]) for key in ("ids", "attention_mask"))
        hidden = session.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": numpy.zeros_like(ids)})[
            0
        ]
        vectors = (hidden * mask[..., None]).sum(1) / mask.sum(1)[:, None]
        return vectors / numpy.linalg.norm(vectors, axis=1, keepdims=True)

    texts = [f"{p['product_name']}. {p['category hierarchy']}. {p['product_description']}" for p in products]
    matrix = numpy.concatenate([embed(texts[i : i + 64]) for i in range(0, len(texts), 64)])
    return lambda query: [products[i]["product_id"] for i in numpy.argsort(-(matrix @ embed([query])[0]))[:50]]


def main():
    products, queries = read(sys.argv[1], "product.csv"), read(sys.argv[1], "query.csv")
    labels = defaultdict(dict)
    for line in read(sys.argv[1], "label.csv"):
        labels[line["query_id"]][line["product_id"]] = GAIN[line["label"]]

    feed = os.path.join(tempfile.mkdtemp(), "feed.csv")
    with open(feed, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "title", "description", "product_type"])
        for p in products:
            writer.writerow(
                [
                    p["product_id"],
                    p["product_name"] or "no name",
                    f"{p['product_description']} {p['product_features'].replace('|', ' ')}",
                    f"{p['category hierarchy']} {p['product_class']}",
                ]
            )
    catalog = Catalog(feed)

    def words(query):
        return [product.id for product in catalog.search(query)[0][:50]]

    evaluate("priceblind", words, queries, labels)
    if len(sys.argv) > 2:
        vectors = vector_search(sys.argv[2], products)

        def both(query):
            """Reciprocal rank fusion, the usual way to merge two rankings."""
            score = Counter()
            for ranking in (words(query), vectors(query)):
                for rank, product_id in enumerate(ranking):
                    score[product_id] += 1 / (60 + rank)
            return [product_id for product_id, _ in score.most_common(10)]

        evaluate("vectors", vectors, queries, labels)
        evaluate("both", both, queries, labels)


if __name__ == "__main__":
    main()
