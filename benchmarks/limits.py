"""How many products, and how many visitors at the same time?

Usage: uv run python -m benchmarks.limits products WANDS/dataset 43000 200000 ...
       uv run python -m benchmarks.limits visitors WANDS/dataset SECONDS 1 10 40 200 ...

`products` copies the real products of WANDS (see search_quality.py) until the size is reached.
`visitors` starts the real server on a shop of 43,000 products, where visitors ask one question each at the same moment.
The model is a pretend one, which takes SECONDS to answer. With 0, only the work of the server is left.
"""

import csv
import http.client
import itertools
import json
import multiprocessing
import os
import resource
import socket
import sys
import tempfile
import threading
import time

from priceblind import advice
from priceblind.assistant import Conversation
from priceblind.catalog import Catalog
from priceblind.server import App, serve
from priceblind.shop import Shop

csv.field_size_limit(10**9)


def middle(times, share=0.5):
    return sorted(times)[int(len(times) * share)]


def prepare(folder, size):
    """Writes a feed of this size. Returns its path and 200 real queries."""

    def read(name):
        with open(os.path.join(folder, name), encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file, delimiter="\t"))

    path = os.path.join(tempfile.gettempdir(), f"feed-{size}.csv")
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "title", "description", "product_type", "price"])
        for number, p in enumerate(itertools.islice(itertools.cycle(read("product.csv")), size)):
            writer.writerow(
                [
                    number,
                    p["product_name"] or "no name",
                    f"{p['product_description']} {p['product_features']}",
                    p["category hierarchy"],
                    f"{5 + number % 900}.00",
                ]
            )
    return path, [query["query"] for query in read("query.csv")][:200]


def products(folder, size):
    path, queries = prepare(folder, size)
    started = time.time()
    catalog = Catalog(path)
    loaded = time.time() - started
    times = []
    for query in queries:
        started = time.time()
        catalog.search(query)
        times.append(time.time() - started)
    os.utime(path, (1, 1))  # the export has just replaced the file
    catalog.search("chair")
    memory = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(
        f"{size:>9,} products: ready in {loaded:.0f} s, search {middle(times) * 1000:.0f} ms"
        f" (one in ten above {middle(times, 0.9) * 1000:.0f} ms),"
        f" up to {memory:,.0f} MB while the file is being replaced",
        flush=True,
    )
    os.remove(path)


def pretend_model(settings, messages, tools):
    """Three calls per question: it asks for a search, it answers, then it checks this answer."""
    time.sleep(settings["seconds"] / 3)
    if advice.is_check(messages):
        return {"content": "OTHER"}, (0, 0)
    if messages[-1]["role"] != "user":
        return {"content": "This one fits [P1]."}, (0, 0)
    search = {"name": "search_products", "arguments": json.dumps({"words": messages[-1]["content"]})}
    return {"content": "", "tool_calls": [{"id": "1", "type": "function", "function": search}]}, (0, 0)


def ask(port, question, times):
    """One visitor. An answer without a product is a failure: it would make the server look fast."""
    started = time.time()
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=600)
    connection.request("POST", "/ask", json.dumps({"question": question}))
    if json.load(connection.getresponse())["products"]:
        times.append(time.time() - started)


def visitors(folder, seconds, counts):
    catalog, queries = prepare(folder, 43000)
    settings = os.path.join(tempfile.gettempdir(), "limits.toml")
    with open(settings, "w", encoding="utf-8") as file:
        file.write(f'name = "Big shop"\ncatalog = "{catalog}"\nprice_example = "1,234.56 €"\n')
        file.write("max_questions_per_day = 1000000\n")
    shop = Shop(settings)
    shop.model = {"seconds": seconds}
    app = App(shop, lambda: Conversation(shop, pretend_model))
    listener = socket.create_server(("127.0.0.1", 0))
    # In another process, as in real life: the visitors must not slow the server down.
    server = multiprocessing.get_context("fork").Process(target=serve, args=(app, listener))
    server.start()
    for count in counts:
        times = []
        port = listener.getsockname()[1]
        threads = [threading.Thread(target=ask, args=(port, queries[n % 200], times)) for n in range(count)]
        started = time.time()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        print(
            f"{count:>5} questions at once: {len(times)} answered, half in {middle(times):.1f} s,"
            f" all in {max(times):.1f} s, that is {count / (time.time() - started):.1f} questions per second",
            flush=True,
        )
    server.terminate()
    server.join()
    os.remove(catalog)
    os.remove(settings)


if __name__ == "__main__":
    if sys.argv[1] == "products":
        for size in sys.argv[3:]:
            products(sys.argv[2], int(size))
    else:
        visitors(sys.argv[2], float(sys.argv[3]), [int(count) for count in sys.argv[4:]])
