"""How many tokens does a conversation use? Whole conversations, in three shops: coffee, furniture and bikes.

Usage: uv run python -m benchmarks.tokens MODEL_URL MODEL_NAME WANDS/dataset results.csv
MODEL_URL is an OpenAI-style address.
"""

import csv
import os
import sys
import tempfile

from priceblind import llm
from priceblind.assistant import Conversation
from priceblind.cli import DEMO
from priceblind.shop import Shop

csv.field_size_limit(10**9)
COFFEE = [
    [
        "I want to start making espresso at home, what do I need?",
        "Is the cheaper one good enough for a beginner?",
        "Which grinder goes with it?",
        "How much is that in total, and how fast can I get it in 75011?",
    ],
    ["Which grinder is the quietest?", "Can I use it for espresso?", "And for a moka pot?", "Do you have it in white?"],
    [
        "Je cherche un cadeau à moins de 40 € pour quelqu'un qui boit du café filtre.",
        "Il a déjà une balance, autre chose ?",
        "Est-ce qu'on peut le mettre au lave-vaisselle ?",
        "Vous livrez en combien de temps à Lyon, 69003 ?",
    ],
    [
        "Which tamper do I need for a First Shot machine?",
        "What else is worth buying to clean it?",
        "Can I return it if it does not fit?",
    ],
    ["Quelle bouilloire pour le thé vert ?", "Elle garde l'eau chaude combien de temps ?", "Il y a moins cher ?"],
]
FURNITURE = [
    [
        "I need a small desk for a bedroom corner.",
        "One with drawers?",
        "Is it hard to put together?",
        "Do you have a chair that goes with it?",
    ],
    ["Looking for an outdoor rug that can stay in the rain.", "Bigger, at least 8 feet long.", "How do I clean it?"],
    ["Which mattress is best for back pain?", "I sleep on my side.", "And a pillow?", "Anything under $100?"],
    ["I want a bathroom cabinet with a mirror.", "Does it have a light?", "What are the exact dimensions?"],
]
BIKES = [
    ["Je cherche un vélo pour ma fille de 5 ans.", "Il est lourd ?", "Et un casque pour elle ?"],
    [
        "J'ai crevé. Qu'est-ce qu'il me faut pour réparer ?",
        "Mes pneus sont en 700 x 35.",
        "Vous pouvez le faire pour moi ?",
    ],
    ["Quel antivol pour la gare ?", "Il pèse combien ?", "Vous avez moins lourd ?"],
    ["Un éclairage pour rouler la nuit ?", "Il tient combien de temps ?", "Vous livrez à Nantes, 44000 ?"],
]


def furniture_shop(folder):
    """5,000 real products of WANDS, with made-up prices."""
    path = os.path.join(tempfile.mkdtemp(), "shop.toml")
    with (
        open(os.path.join(folder, "product.csv"), encoding="utf-8", newline="") as source,
        open(os.path.join(os.path.dirname(path), "feed.csv"), "w", encoding="utf-8", newline="") as feed,
    ):
        writer = csv.writer(feed)
        writer.writerow(["id", "title", "description", "product_type", "price"])
        for number, p in enumerate(csv.DictReader(source, delimiter="\t")):
            if number % 9 == 0:
                writer.writerow(
                    [
                        number,
                        p["product_name"] or "no name",
                        f"{p['product_description']} {p['product_features']}",
                        p["category hierarchy"],
                        f"{15 + number * 7 % 800}.00",
                    ]
                )
    with open(path, "w", encoding="utf-8") as file:
        file.write(
            'name = "Home shop"\ncatalog = "feed.csv"\nprice_example = "$1,234.56"\n'
            'info = "Delivery in 3 to 5 days. Returns are accepted for 30 days.'
            ' Call us at the number at the top of the page."\n'
        )
    return Shop(path)


def main():
    url, name, wands, path = sys.argv[1:5]
    requests = []

    def ask(model, messages, tools):
        message, tokens = llm.ask(model, messages, tools)
        requests.append(tokens)
        return message, tokens

    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["shop", "conversation", "question", "requests", "tokens_read", "tokens_written"])
        bikes = Shop(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bike_shop", "shop.toml"))
        for shop_name, shop, conversations in (
            ("coffee", Shop(DEMO), COFFEE),
            ("furniture", furniture_shop(wands), FURNITURE),
            ("bikes", bikes, BIKES),
        ):
            shop.model = {"url": url, "name": name, "timeout": 900}
            for number, questions in enumerate(conversations, 1):
                conversation = Conversation(shop, ask)
                for position, question in enumerate(questions, 1):
                    requests.clear()
                    answer = conversation.ask(question)
                    writer.writerow(
                        [
                            shop_name,
                            number,
                            position,
                            len(requests),
                            sum(r for r, _ in requests),
                            sum(w for _, w in requests),
                        ]
                    )
                    file.flush()
                    print(
                        shop_name,
                        number,
                        position,
                        requests,
                        question,
                        "->",
                        answer["text"][:200].replace("\n", " "),
                        flush=True,
                    )


if __name__ == "__main__":
    main()
