"""A shop to test is a folder: shop.toml, its catalogue, questions.json, and about.json if there is more to say."""

import dataclasses
import hashlib
import json
from pathlib import Path

from benchmarks.stop import Stop, read
from priceblind.shop import Shop

HERE = Path(__file__).parent
GARDEN = HERE / "garden_shop"  # the reference shop: the one of the public figures
QUESTION = {"id": str, "question": str, "key": str, "kind": str, "amounts": list, "facts": dict}
NEEDED = {"id", "question", "key"}
ABOUT = {"shop_type": "what it sells", "catalog_source": "where its catalogue comes from"}
NOT_ON_THE_SCREEN = {"catalog", "model", "log", "max_questions_per_day"}


class ShopFolder:
    """A shop, its questions, and the facts without which two runs cannot be compared later."""

    def __init__(self, folder):
        self.path = Path(folder).resolve()
        self.id = self.path.name
        self.questions = read(self.path / "questions.json", parse_questions)
        shop, about = read(self.path / "shop.toml", Shop), self.path / "about.json"
        catalog = self.path / shop.settings["catalog"]
        files = [self.path / "shop.toml", catalog, self.path / "questions.json", about]
        self.facts = {
            "shop_id": self.id,
            "shop_sha256": hash_shop(shop),
            "shop_files_sha256": {file.name: hash_file(file) for file in files if file.exists()},
            "shop_source": "code" if self.path.is_relative_to(HERE) else "private",
            "shop_language": shop.settings.get("language", "en"),
            "shop_products": len(shop.catalog.products),
            **dict.fromkeys(ABOUT),  # only a person knows these: the same .tsv comes from more than one program
            **(read(about, parse_about) if about.exists() else {}),
        }

    def open(self, block):
        """The shop with this model. It keeps no log: these questions are not those of customers."""
        shop = Shop(self.path / "shop.toml")
        shop.model, shop.log = block, None
        return shop


def load(folders):
    shops = [ShopFolder(path) for path in dict.fromkeys(Path(folder).resolve() for folder in folders)]
    if len({shop.id for shop in shops}) < len(shops):
        raise Stop("Two folders have the same name: the results could not tell these shops apart")
    return shops


def load_questions(folders):
    """The present questions of these shops, found by their words: {shop_id: {question: its line in questions.json}}."""
    return {shop.id: {line["question"]: line for line in shop.questions} for shop in load(folders)}


def parse_questions(path):
    questions = json.loads(path.read_bytes())
    for line in questions:
        shown = json.dumps(line, ensure_ascii=False)
        if not isinstance(line, dict) or not NEEDED <= line.keys() <= QUESTION.keys():
            raise ValueError(f"a question has id, question, key, and if needed kind, amounts, facts, not {shown}")
        if not all(isinstance(value, QUESTION[name]) for name, value in line.items()):
            raise ValueError(f"a value is not of the right kind in {shown}")
        if not all(isinstance(amount, str) for amount in line.get("amounts", [])):
            raise ValueError(f'an amount is written between quotes, as on the screen, like "24,90", not {shown}')
    if not questions or len({line["id"] for line in questions}) < len(questions):
        raise ValueError("it needs at least one question, and each one its own id")
    return questions


def parse_about(path):
    about = json.loads(path.read_bytes())
    if unknown := about.keys() - ABOUT.keys():
        raise ValueError(f"unknown name {', '.join(sorted(unknown))}. Accepted: {', '.join(sorted(ABOUT))}")
    return {name: None if value == "" else value for name, value in about.items()}  # empty: the schema says unknown


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hash_shop(shop):
    """What the program read, not the files: a CSV and a database that give the same products give the same hash."""
    settings = {name: value for name, value in shop.settings.items() if name not in NOT_ON_THE_SCREEN}
    products = [dataclasses.asdict(product) for _, product in sorted(shop.catalog.products.items())]
    return hashlib.sha256(
        json.dumps([settings, products], ensure_ascii=False, sort_keys=True, default=plain).encode()
    ).hexdigest()


def plain(value):
    """The prices, the dates of a sale and the currencies, for JSON."""
    return sorted(value) if isinstance(value, set) else str(value)
