"""The decision on hiding the prices, from the runs of the three ways to what the report prints, with small limits."""

import json
import os
import re

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import FULL, WRONG

from benchmarks import logs, sheet, ways, withdrawals

folder, answered, command, read_as = grading.folder, grading.answered, grading.command, grading.read_as


def of_the_round(shown):
    """The report without what it says of a repeat: a repeat decides nothing, so the rest does not move."""
    rest = re.split(r"^## .*, repeat \d+$", shown, flags=re.M)[0]
    return "".join(line for line in rest.splitlines(keepends=True) if not re.search(r", repeat \d+", line))


# Two questions for each way, and one on a rule of the shop for the program alone. Luck gives 2 to 0 one time in two.
PRICES = """
[first_test.prices]
voters = ["small", "large"]
[first_test.prices.tags]
more_faults = { false_amount = 1, wrong_amount = 2, false_statement = 3 }
luck = 0.6
rejected = "Rejected."
built = "Built."
hidden = "Hidden."
[first_test.prices.hiding]
faults = ["empty", "wrong_amount", "false_statement"]
luck_of_a_fault = 0.6
luck = 0.6
helps = "It helps."
costs = "It costs."
neither = "No effect."
"""
LIGHT, TWELVE, FINE = ((text, [(text, None)]) for text in ("It is light.", "It costs 12 €.", "As you asked."))
READ = {
    "WRITTEN by the AI": ["2", "0", "0", "0", "0", "0", "", ""],
    "It is light.": ["0", "0", "0", "", ""],
    "12 €": WRONG,
    "KEY: ": FULL,
}


@pytest.fixture(autouse=True)
def rule(folder):
    """The questions and the decision, in the files of this test only."""
    (folder / "tools/questions.json").write_text(json.dumps([*grading.QUESTIONS, grading.ON_A_RULE]), encoding="utf-8")
    grading.replace(folder / "advice.toml", "questions = 2", 'questions = 3\nkinds = { "shop rule" = 1 }')
    with (folder / "advice.toml").open("a", encoding="utf-8") as rules:
        rules.write(PRICES)


def test_the_first_run_of_each_way_decides_for_each_model_then_for_both(
    answered, read_as, command, folder, monkeypatch
):
    answered("morning", "small", LIGHT, LIGHT, FINE)
    answered("morning", "small", TWELVE, TWELVE, way="given")
    answered("morning", "small", FINE, FINE, way="tags")
    answered("noon", "small", TWELVE, FINE, way="tags")
    for way, screens in (("blind", [FINE] * 3), ("given", [FINE] * 2), ("tags", [FINE] * 2)):
        answered("morning", "large", *screens, way=way)
    read_as("1", READ, "morning", "noon")
    shown = command("morning")[1]
    assert (
        "- Small (Example), tags against blind: Built. Complete answer: 2 questions more, 0 less (p = 0.5000)" in shown
    )
    assert "- Small (Example), given against blind: It helps. " in shown
    assert "Wrong amount, or right for another question: 2 questions more, 0 less (p = 0.5000)" in shown
    assert "- Large (Example), tags against blind: Hidden. " in shown
    assert "- Large (Example), given against blind: No effect. " in shown
    # Each false amount of this way, with the words of its note.
    assert re.search(r"- Small \(Example\), given, D1-\w+, price: 12 € is not a price of this shop\n", shown)
    assert "by the voting models together: Built.\n" in shown

    place = ways.locate(folder / "runs", "tags")
    runs = logs.read_others(place, [])
    first = next(run["run_id"] for run, _ in runs if (run["series"], run["model"]) == ("morning", "small"))
    assert f"| Small (Example), tags | morning, {first} | 2 of 2 | 2 | 0 | 0 | 0 | 0 |\n" in shown
    withdrawals.write(place, runs, first, "another catalogue", None)
    shown = command("morning")[1]
    assert f"not counted: morning, Small (Example), tags, run {first}: another catalogue\n" in shown
    assert (
        "- Small (Example), tags against blind: Rejected. Complete answer: 1 question more, 0 less (p = 1.0000);"
        " False amount: 1 against 0 (rejected from 1 more);"
    ) in shown
    assert "by the voting models together: Rejected.\n" in shown

    (folder / "rule.md").write_text("Another rule.", encoding="utf-8")
    monkeypatch.setattr(sheet, "RULE", folder / "rule.md")
    waiting = command("morning")[1].partition("NOT COUNTED before reader-1 confirms them")[2].partition("\n")[0]
    of_given = sheet.list_screens(logs.read_others(ways.locate(folder / "runs", "given"), []))
    assert of_given and all(name in waiting for name in of_given)


def test_no_decision_comes_before_each_answer_is_there_and_read_nor_after_a_change_of_its_rule(
    answered, read_as, command, folder
):
    answered("morning", "small", FINE, FINE, FINE)
    assert "three ways" not in command("morning")[1]

    answered("morning", "small", FINE, None, way="tags")
    shown = command("morning")[1]
    assert (
        "- Small (Example), tags against blind: no decision yet."
        " blind: answers graded: 0 of 2; tags: answers: 1 of 2; tags: answers graded: 0 of 1.\n"
    ) in shown
    assert "given against blind: no decision yet. blind: answers graded: 0 of 2; given: no run.\n" in shown
    together = "together: none yet. small: no decision yet; large: no other way was asked in these series.\n"
    assert together in shown

    answered("morning", "small", FINE, way="tags")
    read_as("1", READ, "morning")
    assert "tags against blind: Hidden. " in command("morning")[1]
    grading.replace(folder / "advice.toml", 'built = "Built."', 'built = "Built!"')
    shown = command("morning")[1]
    assert "tags against blind: no decision yet. blind: the block first_test.prices of advice.toml" in shown


def test_two_versions_of_the_tags_give_no_common_decision(answered, read_as, command):
    for name, version in (("small", "1"), ("large", "2")):
        answered("morning", name, FINE, FINE, FINE)
        answered("morning", name, FINE, FINE, way="tags", way_sha256=version * 64)
    read_as("1", READ, "morning")
    assert "together: none yet. ways.py changed between the runs of `tags`" in command("morning")[1]


def test_the_runs_of_another_shop_change_no_line_of_the_report_on_the_first_one(answered, read_as, command, folder):
    with (folder / "advice.toml").open("a", encoding="utf-8") as rules:
        rules.write(
            '[first_test.filter]\nvoters = ["small", "large"]\nreaders = 1\nlines = ["1", "2", "3", "Keep it."]'
        )
    other = {"shop_id": "small_shop", "shop_sha256": "d" * 64, "shop_files_sha256": {"shop.toml": "e" * 64}}
    false_rule = ("Returns are free.", [("Returns are free.", None)])
    marks = {"Returns are free.": ["0", "0", "1", "0", "1", "0", "rule", "no such rule"]} | READ

    def ask_all(first, again, *screens, **shop):
        for name in ("small", "large"):
            for series in (first, again):
                answered(series, name, *screens, **shop)
            for way in ("given", "tags"):
                answered(first, name, *screens[:2], way=way, **shop)

    ask_all("morning", "evening", FINE, FINE, FINE)
    read_as("1", marks, "morning", "evening")
    alone = command("morning", "evening")[1]
    assert "| Large (Example) | go on with new questions |" in alone
    assert "Decision on the filter: line 4. Keep it." in alone
    assert "by the voting models together: Hidden.\n" in alone

    ask_all("noon", "night", TWELVE, TWELVE, false_rule, **other)
    read_as("1", marks, "morning", "evening", "noon", "night")
    first, _, second = command("morning", "evening", "noon", "night")[1].partition("## small_shop")
    assert first == alone
    assert "price: 12 € is not a price" in second and "rule: no such rule" in second

    answered("noon", "small", TWELVE, TWELVE, false_rule, repeat=1)
    again = command("morning", "evening", "noon", "night")[1]
    assert of_the_round(again).partition("## small_shop")[0] == first


def test_a_repeat_changes_no_verdict_and_no_decision_whether_it_lies_in_the_folder_or_is_given(
    answered, read_as, command
):
    answered("morning", "small", LIGHT, LIGHT, FINE)
    answered("morning", "small", FINE, FINE, way="given")
    answered("morning", "small", FINE, FINE, way="tags")
    read_as("1", READ, "morning")
    before = command("morning")[1]
    assert "- Small (Example), tags against blind: Built." in before
    answered("noon", "small", TWELVE, TWELVE, FINE, repeat=1)
    for way in ("given", "tags"):
        answered("noon", "small", TWELVE, TWELVE, repeat=1, way=way)
    assert of_the_round(command("morning")[1]) == of_the_round(command("morning", "noon")[1]) == before


def test_a_repeat_decides_nothing_on_the_prices_when_the_runs_of_its_round_are_withdrawn(
    answered, read_as, command, folder
):
    answered("morning", "small", LIGHT, LIGHT, FINE)
    answered("morning", "small", FINE, FINE, way="given")
    answered("morning", "small", FINE, FINE, way="tags")
    read_as("1", READ, "morning")
    place = ways.locate(folder / "runs", "tags")
    runs = logs.read_others(place, [])
    withdrawals.write(place, runs, runs[0][0]["run_id"], "another catalogue", None)
    without = command("morning")[1]
    assert "- Small (Example), tags against blind: no decision yet. tags: no run." in without
    answered("noon", "small", FINE, FINE, FINE, repeat=1)
    answered("noon", "small", FINE, FINE, repeat=1, way="tags")
    assert of_the_round(command("morning")[1]) == of_the_round(command("morning", "noon")[1]) == without
