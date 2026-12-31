"""Command line."""

import argparse
import http.client
import json
import logging
import socket
import sys
import threading
import webbrowser
from collections import Counter
from importlib.metadata import version
from importlib.resources import files
from typing import Any

from priceblind import advice
from priceblind.assistant import RESULTS, Conversation
from priceblind.catalog import AVAILABILITY, COLUMNS, Product, count_with_safety_text
from priceblind.demo import recorded
from priceblind.guard import shop_lines
from priceblind.llm import LIMITS, longest_answer, read_key
from priceblind.safety import SAFETY_COLUMN, to_lines
from priceblind.server import App, Trial, serve
from priceblind.shop import Shop

DEMO = str(files("priceblind") / "demo" / "shop.toml")
PORT = 25463  # "BLIND" on a phone keypad, registered by nobody
LINES = 10  # in each table of the report

log = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")  # to stderr, so visible at once even in a file
    parser = argparse.ArgumentParser(prog="priceblind", description="A shop assistant that is never told a price.")
    parser.add_argument("--version", action="version", version=f"priceblind {version('priceblind')}")
    commands = parser.add_subparsers(required=True)
    for name, run, text in (
        ("demo", demo, "try it now: recorded answers without a shop file, or your own shop with one"),
        ("check", check, "read the catalogue and show what to compare with your site"),
        ("chat", chat, "talk to the assistant in the terminal"),
        ("serve", start_server, "serve the chat box for your shop page"),
        ("report", report, "what customers looked for, and the words that match no product"),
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
    except (OSError, KeyError, ValueError) as error:
        sys.exit(f"{type(error).__name__}: {error}")
    except http.client.HTTPException as error:  # not its text: it can hold the words of the provider
        sys.exit(f"{type(error).__name__}: the answer of the provider is broken or cut")
    except (KeyboardInterrupt, EOFError):
        print()


def demo(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop or DEMO)
    if arguments.shop:
        check_ready(shop)
        app = App(shop, demo=True)
    else:
        trial = Trial(lambda words: Conversation(shop, recorded.with_answer(words)), recorded.examples())
        app = App(shop, lambda: Conversation(shop, recorded.ask), recorded.questions(), demo=True, trial=trial)
        print("No model is running: these answers were recorded with a real one. Prices and checks are live,")
        print("except the result of the safety check: it is younger than these answers, and was written by hand.")
    listener = open_usual_port(arguments.host) if arguments.port is None else open_port(arguments.host, arguments.port)
    address = address_of(listener)
    print(f"Open {address} (Ctrl+C to stop)", flush=True)
    # In a thread: some browsers of the terminal give the hand back only when they are closed.
    threading.Thread(target=webbrowser.open, args=[address], daemon=True).start()
    serve(app, listener)


def start_server(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop)
    check_ready(shop)
    for warning in warnings(shop):
        log.warning(warning)
    if not shop.settings.get("site"):
        log.warning(
            "site is not set: the chat box stays invisible on the pages of any other address than this program."
            " Write the address of your shop in the settings file"
        )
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
    if key and not read_key(shop.model):
        sys.exit(
            f"The environment variable {key} is empty: put the key of your model in it,"
            " or correct key_env in the settings file."
        )
    if shop.log:
        try:
            open(shop.log, "a").close()
        except OSError as error:
            sys.exit(f"The log cannot be written: create its folder, or correct log in the settings file. ({error})")


def warnings(shop: Shop) -> list[str]:
    """What is accepted, but can mislead a customer: `check` prints it, and `serve` logs it."""
    found, products = [], shop.catalog.products.values()
    unknown = Counter(product.stock for product in products if product.availability == "unknown")
    if unknown:
        examples = ", ".join(repr(value) for value, _ in unknown.most_common(5))
        found.append(
            f"{unknown.total()} product(s) with an availability that is not understood, like {examples}:"
            f" they never count as in stock. Write {', '.join(AVAILABILITY)}"
        )
    wrong_sale = sum(product.sale_is_wrong for product in products)
    if wrong_sale:
        found.append(
            f"{wrong_sale} product(s) with a sale price above the normal price, or with no normal price:"
            ' the sale is ignored, the normal price is shown ("on request" when there is none)'
        )
    no_words = sum(product.has_empty_safety_text for product in products)
    if no_words:
        found.append(
            f"{no_words} product(s) with a type of safety text but no text, in {SAFETY_COLUMN}:"
            " the customer does not see this warning. Correct what the export writes"
        )
    mistaken = shop.catalog.mistaken_for_versions()
    if mistaken:
        product, other = mistaken[0]
        found.append(
            f"{len(mistaken)} product(s) with no item_group_id, whose id is the item_group_id of products with another"
            f" title, like {product.title!r} ({product.id}) and {other.title!r} ({other.id}): they are shown as"
            " versions of one product. Give the product another id or, if it is one of the versions, this item_group_id"
        )
    if "max_age_hours" not in shop.settings and any(product.price is not None for product in products):
        found.append("max_age_hours is not set: if the export stops, the old prices stay on display")
    if "delivers_to" in shop.settings and not shop.delivery:
        found.append("delivers_to is never shown: it is the heading of the [[delivery]] options, and there are none")
    if not shop.contact:
        found.append(
            "contact is not set: a customer who gets no answer is not told how to reach you, and may leave."
            " Write a phone, an address or a link, with your hours, in one line"
        )
    if shop.model and not longest_answer(shop.model):
        found.append(
            "options, in [model], has no limit of tokens: a model that does not stop writing goes on until the timeout,"
            f" and you pay for it. Add {' or '.join(LIMITS)}, as your provider calls it, for example 600"
        )
    return found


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
        ("without a category", sum(not p.category for p in products)),
        ("without an availability (they count as in stock)", sum(not p.availability for p in products)),
        ("without a link", sum(not p.link for p in products)),
    ):
        if count:
            print(f"  {count} {problem}")
    if shop.catalog.problems:
        print(f"  {len(shop.catalog.problems)} left out, for example:")
    for problem in shop.catalog.problems[:10]:
        print(f"    {problem}")
    columns = shop.catalog.columns
    for title, names in (
        ("read", [name for name in COLUMNS if name in columns]),
        ("ignored", [name for name in columns if name not in COLUMNS]),
        ("not in the file", [name for name in COLUMNS if name not in columns]),
    ):
        print(f"  columns {title}: {', '.join(names) or 'none'}")
    # Also when there is none: this is how a merchant sees that the column has another name.
    print(f"  {count_with_safety_text(products)} with a safety text, read in {SAFETY_COLUMN}")
    for warning in warnings(shop):
        print(f"  warning: {warning}")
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
    print("\nWhat customers are told about your shop. Correct or delete what is not yours in the settings file:")
    print(f"  name: {shop.name}")
    print(f"  language: {shop.language}")
    print(f"  notice of the box: {shop.labels['notice']}")
    if shop.delivery:
        print(f"  heading of the delivery list: {shop.labels['delivery']}")
    for option in shop.delivery:
        cost, days = shop.write_price(option["cost"]), shop.delay(option["days"])
        places = (
            "postcodes that start with " + ", ".join(option["postcodes"]) if "postcodes" in option else "all postcodes"
        )
        print(f"  delivery: {option['carrier']}, {cost}, {days}, {places}")
    for line in shop_lines(shop.info):
        print(f"  info: {line}")
    if shop.contact:
        print(f"  contact: {shop.contact}")


def tokens_per_question(shop: Shop, products: list[Product]) -> float:
    """An estimate without any AI, for people who ask three questions. The factors were measured: see docs/cost.md."""
    conversation = Conversation(shop)
    every_call = len(conversation.messages[0]["content"]) + len(json.dumps(conversation.tools))
    sample = products[:: max(1, len(products) // 60)]
    results = len(json.dumps(conversation.for_ai(sample, 300), ensure_ascii=False)) / len(sample) * RESULTS
    # The safety check: its rules, and the last two questions and the answer, 600 characters at most in most cases.
    safety_check = len(json.dumps(advice.to_messages("", ""))) + 600
    return round((1.7 * every_call + 1.4 * results + safety_check) / 3.8, -2)  # 3.8 characters per token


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
            for line in filter(None, (product["versions_in_stock"], product["compared_with"], product["link"])):
                print(f"    {line}")
            if product["safety_texts"]:
                print(f"    {answer['headings']['safety']}")
            for line in to_lines(product["safety_texts"]):
                print(f"    {line}")
        if answer["total"]:
            print(f"  {answer['total']}")
        if answer["delivery"]:
            print(f"  {answer['headings']['delivery']}")
        for option in answer["delivery"]:
            print(f"  {option['carrier']}: {option['cost']}, {option['days']}")
        for line in filter(None, [*answer["info"], answer["contact"]]):
            print(f"  {line}")


def without_a_match(shop: Shop, searches: list[dict[str, Any]]) -> Counter[str]:
    """The searches whose words are never together in a product, each with the nearest product.

    The log also counts nothing found for a budget too low or a product sold out: the words are searched again, alone.
    """
    counts = Counter(search["words"].lower() for search in searches if not search["found"])
    lines: Counter[str] = Counter()
    for words, count in counts.most_common():
        nearest, exact = shop.catalog.search(words)
        if not exact:
            lines[f"{words} (nearest: {nearest[0].title if nearest else 'none'})"] = count
        if len(lines) == LINES:
            break
    return lines


def report(arguments: argparse.Namespace) -> None:
    shop = Shop(arguments.shop)
    if not shop.log:
        raise ValueError('add log = "questions.jsonl" to the settings file first')
    with open(shop.log, encoding="utf-8") as file:
        lines = [json.loads(line) for line in file]
    if not lines:
        raise ValueError("no question answered yet")
    searches = [search for line in lines for search in line["searches"]]
    products = shop.catalog.products
    shown = Counter(product_id for line in lines for product_id in line["shown"] if product_id in products)

    def table(title: str, counter: Counter[str]) -> None:
        print(f"\n{title}")
        for name, count in counter.most_common(LINES):
            print(f"  {count:>5}  {name}")

    read, written = (sum(line["tokens"][i] for line in lines) / len(lines) for i in (0, 1))
    print(f"Questions answered: {len(lines)}, from {lines[0]['time']} to {lines[-1]['time']}")
    print(
        f"Per question: {read:.0f} tokens read, {written:.0f} written,"
        f" {sum(line['seconds'] for line in lines) / len(lines):.1f} s"
    )
    print(f"Sentences removed by the program: {sum(line['removed'] for line in lines)}")
    table("Searched for", Counter(search["words"].lower() for search in searches))
    table(
        "Searched for, and no product has all these words. You may sell it under another name: see the nearest product",
        without_a_match(shop, searches),
    )
    table("Shown most often", Counter({products[i].title: n for i, n in shown.items()}))
    table(
        "Shown but out of stock",
        Counter({products[i].title: n for i, n in shown.items() if products[i].availability == "out_of_stock"}),
    )
