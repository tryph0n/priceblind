"""Command line."""

import argparse
import csv
import json
import logging
import os
import socket
import sys
import threading
import webbrowser
from collections import Counter
from importlib.resources import files

from priceblind.assistant import RESULTS, TOOLS, Conversation
from priceblind.catalog import Product
from priceblind.demo import recorded
from priceblind.server import App, serve
from priceblind.shop import Shop

DEMO = str(files("priceblind") / "demo" / "shop.toml")
PORT = 25463  # "BLIND" on a phone keypad, registered by nobody


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")  # to stderr, so visible at once even in a file
    parser = argparse.ArgumentParser(prog="priceblind", description="A shop assistant that is never told a price.")
    commands = parser.add_subparsers(required=True)
    for name, run, text in (
        ("demo", demo, "try it now: recorded answers without a shop file, or your own shop with one"),
        ("check", check, "read the catalogue and show what to compare with your site"),
        ("chat", chat, "talk to the assistant in the terminal"),
        ("serve", start_server, "serve the chat box for your shop page"),
        ("report", report, "what customers looked for, and what they did not find"),
    ):
        command = commands.add_parser(name, help=text)
        command.set_defaults(run=run)
        command.add_argument("shop", nargs="?" if name == "demo" else None, help="settings file, for example shop.toml")
        if name in ("demo", "serve"):
            default = f"{PORT}, or a free one if it is taken" if name == "demo" else str(PORT)
            command.add_argument("--port", type=int, help=f"default: {default}")
            command.add_argument("--host", default="127.0.0.1", help="default: 127.0.0.1, this computer only")
    arguments = parser.parse_args()
    try:
        arguments.run(arguments)
    except FileNotFoundError as error:
        sys.exit(
            f"{error.filename} does not exist. Put the file there, or correct its name"
            " in the command or in the settings file."
        )
    except (OSError, KeyError, ValueError, SyntaxError, csv.Error) as error:  # SyntaxError: a broken XML file
        sys.exit(f"{type(error).__name__}: {error}")
    except (KeyboardInterrupt, EOFError):
        print()


def demo(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop or DEMO)
    if arguments.shop:
        check_ready(shop)
        app = App(shop, demo=True)
    else:
        app = App(shop, lambda: Conversation(shop, recorded.ask), recorded.questions(), demo=True)
        print("No model is running: these answers were recorded with a real one. Prices and checks are live.")
    listener = open_usual_port(arguments.host) if arguments.port is None else open_port(arguments.host, arguments.port)
    address = address_of(listener)
    print(f"Open {address} (Ctrl+C to stop)", flush=True)
    # In a thread: some browsers of the terminal give the hand back only when they are closed.
    threading.Thread(target=webbrowser.open, args=[address], daemon=True).start()
    serve(app, listener)


def start_server(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop)
    check_ready(shop)
    listener = open_port(arguments.host, PORT if arguments.port is None else arguments.port)
    print(f"{shop.name}: {len(shop.catalog.products)} products, {address_of(listener)}chat.js", flush=True)
    serve(App(shop), listener)


def open_port(host: str, port: int) -> socket.socket:
    """Take the port before its address is announced: it may belong to another program."""
    try:
        socket.create_server((host, 0)).close()  # 0: any free port, so an error here comes from the host
    except OSError as error:
        sys.exit(f"Host {host} cannot be used: give an IPv4 address of this computer with --host. ({error})")
    try:
        return socket.create_server((host, port))
    except (OSError, OverflowError) as error:
        sys.exit(f"Port {port} is not available: choose another one with --port. ({error})")


def open_usual_port(host: str) -> socket.socket:
    try:
        return socket.create_server((host, PORT))
    except OSError:
        return open_port(host, 0)  # 0: any free port


def address_of(listener: socket.socket) -> str:
    host, port = listener.getsockname()
    return f"http://{'localhost' if host == '127.0.0.1' else host}:{port}/"


def check_ready(shop: Shop) -> None:
    """Stop now rather than in front of a customer."""
    if not shop.model:
        sys.exit("There is no [model] in the settings file: see docs/setup.md.")
    key = shop.model.get("key_env")
    if key and not os.environ.get(key, "").strip():
        sys.exit(
            f"The environment variable {key} is empty: put the key of your model in it,"
            " or correct key_env in the settings file."
        )
    if shop.log:
        try:
            open(shop.log, "a").close()
        except OSError as error:
            sys.exit(f"The log cannot be written: create its folder, or correct log in the settings file. ({error})")


def check(arguments: argparse.Namespace) -> None:
    """A sample to compare with the site by hand. It finds systematic errors (tax, sales), not a single wrong price."""
    shop = Shop(arguments.shop)
    products = list(shop.catalog.products.values())
    priced = sorted((p for p in products if p.price is not None), key=lambda p: p.price or 0)
    print(
        f"{len(products)} products, {len(shop.catalog.categories())} categories,"
        f" file is {shop.catalog.age_in_hours():.1f} h old"
    )
    for problem, count in (
        ('without a price (shown as "on request")', len(products) - len(priced)),
        ("without a description, or a very short one", sum(len(p.description) < 20 for p in products)),
        ("with an unknown availability", sum(not p.availability for p in products)),
        (
            "with a sale price above the normal price",
            sum(bool(p.sale_price and p.regular_price and p.sale_price > p.regular_price) for p in products),
        ),
        ("without a link", sum(not p.link for p in products)),
    ):
        if count:
            print(f"  {count} {problem}")
    for problem in shop.catalog.problems[:10]:
        print(f"  left out: {problem}")
    in_file = set().union(*(p.currencies for p in products)) or {"no currency"}
    print(
        f"  prices are shown like {shop.settings['price_example']}, the file says {in_file.pop()}:"
        " it must be the same currency"
    )
    print(
        f"  the AI would read about {tokens_per_question(shop, products):,.0f} tokens per question:"
        " see docs/cost.md for the bill"
    )
    on_sale = [p for p in priced if p.price != p.regular_price][:3]
    spread = priced[:: max(1, len(priced) // 9)][:10]
    print("\nCompare these prices with your site:")
    for product in {p.id: p for p in on_sale + spread}.values():
        print(f"  {shop.price_label(product):>12}  {product.title}  {product.link}")


def tokens_per_question(shop: Shop, products: list[Product]) -> float:
    """An estimate without any AI, for people who ask three questions. The factors were measured: see docs/cost.md."""
    conversation = Conversation(shop)
    every_call = len(conversation.messages[0]["content"]) + len(json.dumps(TOOLS))
    sample = products[:: max(1, len(products) // 60)]
    results = len(json.dumps(conversation.for_ai(sample, 300), ensure_ascii=False)) / len(sample) * RESULTS
    return round((1.7 * every_call + 1.4 * results) / 3.8, -2)  # 3.8 characters per token


def chat(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop)
    check_ready(shop)
    conversation = Conversation(shop)
    print(f"{shop.labels['notice']} (Ctrl+C to stop)")
    while True:
        answer = conversation.ask(input("\n> "))
        print(answer["text"])
        for product in answer["products"]:
            print(
                "  "
                + " | ".join(
                    filter(None, (product["note"], product["title"], product["price"], product["availability"]))
                )
            )
        if answer["total"]:
            print(f"  {answer['total']}")
        for option in answer["delivery"]:
            print(f"  {option['carrier']}: {option['cost']}, {option['days']}")


def report(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop)
    if not shop.log:
        raise ValueError('add log = "questions.jsonl" to the settings file first')
    with open(shop.log, encoding="utf-8") as file:
        lines = [json.loads(line) for line in file]
    if not lines:
        raise ValueError("no question yet")
    searches = [search for line in lines for search in line["searches"]]
    products = shop.catalog.products
    shown = Counter(product_id for line in lines for product_id in line["shown"] if product_id in products)

    def table(title: str, counter: Counter[str]) -> None:
        print(f"\n{title}")
        for name, count in counter.most_common(10):
            print(f"  {count:>5}  {name}")

    read, written = (sum(line["tokens"][i] for line in lines) / len(lines) for i in (0, 1))
    print(f"{len(lines)} questions from {lines[0]['time']} to {lines[-1]['time']}")
    print(
        f"Per question: {read:.0f} tokens read, {written:.0f} written,"
        f" {sum(line['seconds'] for line in lines) / len(lines):.1f} s"
    )
    print(f"Sentences removed by the guard: {sum(line['removed'] for line in lines)}")
    table("Searched for", Counter(search["words"].lower() for search in searches))
    table(
        "Searched for, and nothing in the shop matches", Counter(s["words"].lower() for s in searches if not s["found"])
    )
    table("Shown most often", Counter({products[i].title: n for i, n in shown.items()}))
    table(
        "Shown but out of stock",
        Counter({products[i].title: n for i, n in shown.items() if products[i].availability == "out_of_stock"}),
    )
