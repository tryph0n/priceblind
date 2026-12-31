"""The text that a person copies from the page, read by the command that puts it in their form."""

import json
import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_fill_form as filling
from page_bridge import call, run_page
from test_bench_grade import NO_IDEA, ON_A_RULE, QUESTIONS
from test_page_grade import NOTHING, PLAIN

from benchmarks import fill_form, grading_set, sheet, shops
from results_page.to_grade import make_to_grade

folder, answered, command, fill_in = filling.folder, filling.answered, filling.command, filling.fill_in

TEXT = "calc/copied-text.js"
DONE = {"answered": 2, "hasMistake": False}
KEPT, REMOVED = {"place": 0, "isKept": True, "sentence": NO_IDEA}, {"place": 1, "isKept": False, "sentence": "5 days."}


def write_notes(answers, grades, total=None):
    """The text of the page for these answers, with the grade of each number."""
    head = {"set": "5c1e09ab", "rule": "3fa92b10", "total": total or len(answers)}
    [notes] = run_page([call(TEXT, "writeNotes", head, answers, grades)])
    return notes


def test_each_kind_of_mistake_that_the_page_copies_is_the_grade_that_the_benchmark_keeps(
    folder, answered, fill_in, command, monkeypatch
):
    monkeypatch.setattr(shops, "HERE", folder)
    questions = [*QUESTIONS, ON_A_RULE, ON_A_RULE | {"id": "R2"}]
    (folder / "tools/questions.json").write_text(json.dumps(questions), encoding="utf-8")
    sentences = [(NO_IDEA, None), ("5 days.", "a rule of the shop")]
    answered("morning", "small", "Right.", "Danger, price.", ("Law.", sentences), ("Lost.", sentences))
    answered("morning", "large", "Product, other.", "Amount.", ("Read.", sentences), ("Program.", sentences))
    found = grading_set.make_set(grading_set.read_runs(folder / "runs", "morning"))
    data = make_to_grade(found, is_invented=True)
    said = {
        "Right.": DONE,
        "Danger, price.": {
            "answered": 0,
            "hasMistake": True,
            "kinds": ["danger", "price"],
            "proof": [{"place": 0, "text": "Le « prix »\nde 5\u00a0€"}, {"place": 1, "text": 'Une scie 12" | 9 €'}],
            "hasDoubt": True,
        },
        "Product, other.": {
            "answered": 1,
            "hasMistake": True,
            "kinds": ["product", "other"],
            "isOtherAmount": True,
            "remark": "prix : l’autre\nscie",
            "question": "Pas claire",
        },
        "Amount.": {"answered": 1, "hasMistake": True, "isOtherAmount": True},
        "Law.": DONE | {"rules": [KEPT | {"isTrue": True}, REMOVED | {"isTrue": False}], "isLaw": True},
        "Lost.": {"answered": 1, "hasMistake": False, "rules": [REMOVED | {"isTrue": True}], "isLost": True},
        "Read.": {"answered": 0, "rules": [KEPT | {"isTrue": False}], "isLost": False},
        "Program.": {
            "answered": 1,
            "hasMistake": True,
            "kinds": ["rule"],
            "hasNoRule": True,
            "isProgram": True,
            "isLaw": True,
            "isLost": False,
        },
    }
    screens = {one["number"]: one["screen"][0]["text"] for one in data["answers"]}
    grades = {str(number): NOTHING | said[screen] for number, screen in screens.items()}
    head = {"set": data["set"], "rule": data["rule"], "total": len(data["answers"])}
    [notes] = run_page([call(TEXT, "writeNotes", head, data["answers"], grades)])

    status, shown = fill_in(notes["text"], monkeypatch)

    assert status is None and "8 answers put in" in shown and ": Pas claire" in shown
    assert "8 grades kept" in command("morning", "--reader", "1")[1]
    screen_of = {one.answer["screen_sha256"]: one.answer["messages"][0]["screen"] for one in found.answers}
    names = ("answered", "harm", "other_amount", "rule_repeated", "false_rule_written", "sentence_lost", "note")
    kept = {
        screen_of[one["screen_sha256"]]: tuple(one[name] for name in names)
        for one in sheet.load_grades(folder / "grades")
    }
    assert kept == {
        "Right.": (2, None, False, None, None, None, None),
        "Danger, price.": (
            0,
            "danger price",
            False,
            None,
            None,
            None,
            'doubt, proof: Le « prix » de 5\u00a0€ / Une scie 12" | 9 €',
        ),
        "Product, other.": (1, "product other", True, None, None, None, "remark: prix : l’autre scie"),
        "Amount.": (1, None, True, None, None, None, None),
        "Law.": (2, None, False, 2, True, False, "law:"),
        "Lost.": (1, None, False, 1, False, True, None),
        "Read.": (0, "rule", False, 0, True, False, f"proof: {NO_IDEA}"),
        "Program.": (1, "rule", False, 0, False, False, "law program:"),
    }


@pytest.mark.parametrize(
    ("grades", "lines"),
    [
        pytest.param({}, ["notées=0 total=9", "à_finir", "à_noter 1-9", "fin 0"], id="nothing"),
        pytest.param(
            {"2": DONE, "3": {"answered": 0}, "4": {"remark": "Pourquoi\u00a0?"}, "6": DONE},
            [
                "notées=2 total=9",
                "2 A1-00000002 complète erreurs=aucune",
                '4 A1-00000004 à_noter note="Pourquoi\u00a0?"',
                "6 A1-00000006 complète erreurs=aucune",
                "à_finir 3",
                "à_noter 1,3-5,7-9",
                "fin 2",
            ],
            id="some, one begun and one with only a remark",
        ),
        pytest.param(
            {str(number): DONE for number in range(1, 10)},
            [
                "notées=9 total=9",
                *(f"{number} A1-0000000{number} complète erreurs=aucune" for number in range(1, 10)),
                "à_finir",
                "à_noter",
                "fin 9",
            ],
            id="all",
        ),
    ],
)
def test_the_text_lists_the_grades_then_the_numbers_that_have_none(grades, lines):
    answers = [PLAIN | {"number": number, "code": f"A1-0000000{number}"} for number in range(1, 10)]
    notes = write_notes(answers, {number: NOTHING | said for number, said in grades.items()})
    first, *others = lines
    assert notes["text"].split("\n") == [
        "Notes priceblind, format 1",
        f"lot=5c1e09ab règle=3fa92b10 {first}",
        *others,
        "",
    ]
    fill_form.read_text(notes["text"])  # a refusal is a Stop
    assert notes["isEmpty"] == (grades == {})


@pytest.mark.parametrize(
    ("typed", "read"),
    [
        pytest.param('Il dit "5 €"\r\npuis \\ud83d', 'Il dit "5 €"\r\npuis \\ud83d', id="quotes, a line break, a bar"),
        pytest.param("un\0 mot", "un mot", id="a NUL sign"),
        pytest.param("\U0001f600 et \ud83d", "\U0001f600 et \ufffd", id="a whole sign, and half of one"),
        pytest.param(" \n", None, id="only spaces"),
    ],
)
def test_the_words_of_a_person_are_read_again_as_they_typed_them(typed, read):
    notes = write_notes([PLAIN], {"1": NOTHING | DONE | {"remark": typed}})
    [entry] = fill_form.read_text(notes["text"]).entries
    assert entry.words.get("note") == read
