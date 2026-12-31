"""The answers of a series that a person grades on the page of the results, each one with a number.

The page shows these numbers, and the grades come back with them: the program that writes the file of the page and the
one that reads the grades both take them from here. The numbers and the code of a set change only with its answers,
their keys or the grading rule.

No message here names a series, a model or a file: the person who reads it may be the one who grades.
"""

import hashlib
import json
import re
from typing import NamedTuple

from benchmarks import logs, sheet, shops, ways
from benchmarks.stop import Stop


class Numbered(NamedTuple):
    """An answer to grade. code: from `sheet.code`. answer: as `logs.read_run` gives it, with the present key."""

    number: int
    code: str
    shop_id: str
    shop_language: str
    answer: dict


class GradingSet(NamedTuple):
    """code, rule: what the person copies with the grades. A grade counts only for the same two."""

    code: str
    rule: str
    answers: list[Numbered]


def read_runs(folder, series):
    """All the runs of the series of this name, with the present keys: [(run, answers), ...].

    folder: the one of the runs. Those of each way to give the prices are there, as for the sheet of a reader, and the
    withdrawn ones too: a withdrawal must not change the numbers that a person wrote on paper.
    """
    try:
        runs = logs.find_series(ways.list_places(folder), series)
    except Stop:
        raise Stop(
            "This folder has no run of a series of this name, or one of its runs cannot be read. benchmarks.history"
            " says why"
        ) from None
    logs.use_present_keys(runs, shops.load_present(run["shop_id"] for run, _ in runs))
    return runs


def make_set(runs):
    """The answers to grade of these runs, from 1 in the order of `sheet.list_screens`. runs: from `read_runs`."""
    shop_of = {sheet.code(answer): run for run, answers in runs for answer in answers}
    screens, rule = sheet.list_screens(runs), shorten(sheet.hash_rule())
    numbered = [
        Numbered(number, code, shop_of[code]["shop_id"], shop_of[code]["shop_language"], answer)
        for number, (code, answer) in number_all(screens.items())
    ]
    return GradingSet(name_set(rule, screens), rule, numbered)


def number_all(answers):
    """[(number, answer), ...]: the first one has the number 1. answers: in the order of `sheet.list_screens`."""
    return list(enumerate(answers, 1))


def read_question_id(code):
    """The id of the question of an answer, from its code: `code` of sheet.py puts 8 signs of a hash after it."""
    return re.sub("-[0-9a-f]{8}$", "", code)


def name_set(rule, codes):
    """The code of a set. codes: those of its answers, in the order of their numbers."""
    return shorten(hashlib.sha256(json.dumps([rule, *codes]).encode()).hexdigest())


def shorten(digest):
    """The signs of a hash that a person sees, as many as in the code of an answer."""
    return digest[:8]
