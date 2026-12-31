"""A French text that a person reads uses the apostrophe U+2019, not the key of the keyboard (Unicode 18, 6.2.7)."""

import re
from pathlib import Path

import pytest

from priceblind.shop import LABELS

REPOSITORY = Path(__file__).resolve().parents[1]
# After a letter, and before a letter, a tag, a quotation mark or a variable. The files hold no English "it's".
STRAIGHT = re.compile(r"[^\W\d]'(?=[\w<«&$])|&#0*39;|&#x27;|&apos;")


@pytest.mark.parametrize(
    "file",
    [
        "docs/index.html",
        "docs/calculateur.html",
        "benchmarks/bike_shop/shop.toml",
        "benchmarks/garden_shop/shop.toml",
        "benchmarks/stationery_shop/shop.toml",
        "benchmarks/stationery_shop/catalog.csv",
        "results_page/invented/answers.py",
        "results_page/site/noter.html",
        "results_page/site/screens/grade-form-words.js",
        "results_page/site/screens/grade-help-words.js",
        "results_page/site/screens/grade-send-words.js",
        "results_page/site/screens/grade-words.js",
    ],
)
def test_a_french_file_has_no_straight_apostrophe(file):
    lines = (REPOSITORY / file).read_text(encoding="utf-8").splitlines()
    found = [f"{file}:{number}: {line.strip()[:80]}" for number, line in enumerate(lines, 1) if STRAIGHT.search(line)]
    assert not found, "write ’ (U+2019) in a French text:\n" + "\n".join(found)


def test_a_french_label_has_no_straight_apostrophe():
    found = [f"labels fr, {name}: {text}" for name, text in LABELS["fr"].items() if "'" in text]
    assert not found, "write ’ (U+2019) in a French text:\n" + "\n".join(found)
