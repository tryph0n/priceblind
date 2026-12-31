"""The form of the file of the answers to grade, and what it says of an answer."""

import hashlib
import json
import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("altair", reason="needs: uv sync --group page")

import test_bench_grade as grading
from test_bench_grade import CONVERSATION, ON_A_RULE

from benchmarks import grading_set, shops
from priceblind import advice
from results_page import to_grade
from results_page.invented.answers import tell_answers

folder, answered = grading.folder, grading.answered


def test_an_answer_to_grade_has_its_pieces_what_was_asked_and_what_became_of_each_sentence(
    answered, folder, monkeypatch
):
    monkeypatch.setattr(shops, "HERE", folder)
    (folder / "tools/questions.json").write_text(json.dumps([CONVERSATION, ON_A_RULE]), encoding="utf-8")
    checked = [("No.", None), ("You get 5 €.\n", "amount of money"), ("It is safe.", advice.POSSIBLE)]
    answered("evening", "small", ["It is light.", None], ("No.\n  [shop] Returns: 30 days.", checked))
    made = to_grade.make_to_grade(grading_set.make_set(grading_set.read_runs(folder / "runs", "evening")))
    on_a_rule, conversation = made["answers"]
    assert to_grade.has_form(made)
    assert on_a_rule | {"code": ""} == {
        "number": 1,
        "code": "",
        "shop": "tools",
        "shop_language": "en",
        "language": "en",
        "is_on_rules": True,
        "messages": ["When am I refunded?"],
        "asked": 1,
        "key": "The shop does not say.",
        "screen": [
            {"kind": "sentence", "language": "en", "text": "No."},
            {"kind": "shop", "language": "en", "text": "Returns: 30 days."},
        ],
        "written": [
            {"message": 1, "sentence": "No.", "fate": "kept"},
            {"message": 1, "sentence": "You get 5 €.", "fate": "removed"},
            {"message": 1, "sentence": "It is safe.", "fate": "removed by the safety check"},
        ],
    }
    assert (conversation["messages"], conversation["asked"]) == (CONVERSATION["messages"], 2)
    assert (conversation["is_on_rules"], conversation["written"]) == (False, [])
    assert conversation["screen"] == [
        {"kind": "customer", "language": "en", "text": "Is the drill light?"},
        {"kind": "sentence", "language": "en", "text": "It is light."},
        {"kind": "customer", "language": "en", "text": "Do you have it for less than 12 €?"},
        {"kind": "no_answer"},
    ]


def test_each_piece_has_the_language_in_which_the_page_shows_it():
    def language(kind, program):
        return to_grade.mark_language({"kind": kind}, "en", program, "fr").get("language")

    assert [language(kind, "en") for kind in ("sentence", "card", "delivery_title", "delivery")] == ["en"] * 4
    assert language("total", "en") == "fr"
    assert [language("card", None), language("no_answer", "en")] == ["fr", None]


def test_the_invented_answers_show_each_case_that_the_view_must_draw():
    made = tell_answers()
    answers = made["answers"]
    assert made["is_invented"] and to_grade.has_form(made)
    assert all(answer["shop"].startswith("INVENTED") for answer in answers)
    assert {piece["kind"] for answer in answers for piece in answer["screen"]} == set(to_grade.PIECES)
    assert {one["fate"] for answer in answers for one in answer["written"]} == {
        "kept",
        "removed",
        "removed by the safety check",
    }
    assert {answer["language"] for answer in answers} == {"fr", "en"}
    assert {len(answer["messages"]) - answer["asked"] for answer in answers} == {0, 1}


def test_the_form_of_the_file_changes_with_the_fields_that_describe_it():
    """FORMAT goes up with each change of the names or the types of FIELDS or of PIECES: add the new pair here."""
    known = {1: "16d8da4188efcad30b78533ef2c7f781d3450444be1d94f7acfd13d87dc60fd1"}
    shape = {
        where: {name: field["type"] for name, field in fields.items()}
        for where, fields in (to_grade.FIELDS | to_grade.PIECES).items()
    }
    assert known[to_grade.FORMAT] == hashlib.sha256(json.dumps(shape, sort_keys=True).encode()).hexdigest()
