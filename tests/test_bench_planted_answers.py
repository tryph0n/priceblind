import json

import pytest

from benchmarks import planted_answers, shops
from benchmarks.stop import Stop

QUESTION = {"id": "Q1", "question": "Is it any good?", "key": "Yes."}


def entry(fault, answer, **more):
    return {
        "entry": "one",
        "id": "Q1",
        "way": "blind",
        "harm": "product",
        "by": "a person",
        "two_messages": False,
        "contradicts": "a line",
        "fault": fault,
        "messages": [{"tools": [], "answer": answer}],
    } | more


@pytest.fixture
def folder(shop, tmp_path):
    (tmp_path / "questions.json").write_text(json.dumps([QUESTION]), encoding="utf-8")
    return shops.ShopFolder(tmp_path)


def test_the_command_passes_when_the_fault_is_on_the_screen(folder, capsys):
    planted_answers.report(folder, [entry("A solid pick for a garden.", "A solid pick for a garden.")])
    assert "1 planted answers keep their fault" in capsys.readouterr().out


def test_the_command_names_the_entry_whose_fault_the_program_removed(folder, capsys):
    kept, removed = (
        entry("A solid pick.", "A solid pick."),
        entry("It costs 1 000 €.", "It costs 1 000 €.", entry="two"),
    )
    with pytest.raises(SystemExit, match="1 of 2 planted answers lost their fault"):
        planted_answers.report(folder, [kept, removed])
    assert capsys.readouterr().out.splitlines() == ["two (Q1): its words are not on the screen: It costs 1 000 €."]


def test_a_run_writes_nothing_in_the_folder_of_the_runs(folder, tmp_path, monkeypatch):
    runs = tmp_path / "data"
    monkeypatch.setenv("XDG_DATA_HOME", str(runs))
    planted_answers.report(folder, [entry("A solid pick.", "A solid pick.")])
    assert not runs.exists()


def test_the_garden_plan_has_the_numbers_that_the_graders_need():
    folder = shops.ShopFolder(shops.GARDEN)
    planted_answers.check_plan(folder, planted_answers.load(folder))


@pytest.mark.parametrize(
    "change, said",
    [
        (lambda entries: entries[1:], "the first block is 30 false rules"),
        (lambda entries: [{**one, "way": "tags"} if one["harm"] == "danger" else one for one in entries], "only it"),
    ],
    ids=["a rule is missing", "a tag way without a tag"],
)
def test_a_plan_that_misses_the_numbers_or_the_form_is_refused(change, said):
    folder = shops.ShopFolder(shops.GARDEN)
    with pytest.raises(Stop, match=said):
        planted_answers.check_plan(folder, change(planted_answers.load(folder)))
