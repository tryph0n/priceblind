"""The numbers and the code of the answers that a person grades on the page of the results."""

import json
import os
import re

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import NO_IDEA, QUESTIONS

from benchmarks import grading_set, sheet, shops
from benchmarks.stop import Stop

folder, answered = grading.folder, grading.answered


@pytest.fixture
def tools(folder, monkeypatch):
    """The shop of the test is one of this repository. `tools(key)` corrects the key of its first question."""
    monkeypatch.setattr(shops, "HERE", folder)

    def correct(key):
        lines = [QUESTIONS[0] | {"key": key}, QUESTIONS[1]]
        (folder / "tools/questions.json").write_text(json.dumps(lines), encoding="utf-8")

    return correct


def read(folder):
    return grading_set.make_set(grading_set.read_runs(folder / "runs", "morning"))


def test_a_set_has_each_screen_of_all_the_runs_of_a_series_once_in_the_order_of_the_sheet(tools, answered, folder):
    answered("morning", "small", "Drill bits.", NO_IDEA)
    answered("morning", "large", "Leather.", NO_IDEA)
    answered("morning", "large", "Drill bits, 9,61 €.", NO_IDEA, way="given")
    answered("evening", "large", "Another series", NO_IDEA)
    made = read(folder)
    assert [one.number for one in made.answers] == [1, 2, 3, 4]
    assert made.answers[0].answer["screen"] == NO_IDEA  # D1, which three runs have
    assert {one.answer["screen"] for one in made.answers[1:]} == {"Drill bits.", "Leather.", "Drill bits, 9,61 €."}
    assert [one.code for one in made.answers] == sorted(one.code for one in made.answers)
    assert {(one.shop_id, one.shop_language) for one in made.answers} == {("tools", "en")}


def test_the_code_of_a_set_changes_with_its_answers_its_keys_and_the_rule(tools, answered, folder, monkeypatch):
    answered("morning", "small", "Drill bits.", NO_IDEA)
    codes = [read(folder).code]
    answered("morning", "large", "Leather.", NO_IDEA)
    codes.append(read(folder).code)
    assert read(folder).code == codes[-1]
    tools("Another key.")
    codes.append(read(folder).code)
    assert read(folder).answers[1].answer["question_key"] == "Another key."
    monkeypatch.setattr(sheet, "hash_rule", lambda: "ab" * 32)
    codes.append(read(folder).code)
    assert read(folder).rule == "abababab"
    assert len(set(codes)) == 4 and all(re.fullmatch("[0-9a-f]{8}", code) for code in codes)


def test_a_series_that_cannot_be_read_stops_without_its_name(tools, answered, folder):
    answered("morning", "small", "Drill bits.", NO_IDEA)
    with pytest.raises(Stop) as wrong_name:
        grading_set.read_runs(folder / "runs", "evening")
    (path,) = (folder / "runs/morning").glob("*.eval")
    path.write_bytes(b"cut")
    with pytest.raises(Stop) as damaged:
        grading_set.read_runs(folder / "runs", "morning")
    assert not re.search(f"evening|morning|{folder}", f"{wrong_name.value}{damaged.value}")
