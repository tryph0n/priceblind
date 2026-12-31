"""The end of the whole test: its last report keeps the final result, and a public copy can leave from then on only."""

import json
import os
import re

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_backup as sending
import test_bench_waiting as listing
from test_bench_final import FALSE_PRICE, RIGHT, keep_graders
from test_bench_grade import replace
from test_bench_prices import PRICES
from test_bench_waiting import BLOCK, CASH, MORE

from benchmarks import logs, replies, sheet, shops, whole_test, withdrawals

folder, read_list = listing.folder, listing.read_list
answered, command, settings = sending.answered, sending.command, sending.settings
here, published, refused_in_public = sending.here, sending.published, sending.refused_in_public
SERIES = ("morning", "evening")
KEPT = "The final result of the whole test is kept."


@pytest.fixture
def asked(folder, published, settings, answered):
    """The three runs of the whole test: two of the model that votes, one of the other, and the forms of the graders.

    The graders are refused for the rules of the shop. So a person reads there for the model that votes, and nobody for
    the other one. forms: what the graders said, by screen, when they saw something. unread: the screens that they did
    not read yet. ways: the other ways to give the prices that were asked, when the plan has a decision on the prices.
    """

    def write(forms=(), unread=(), others=("large",), ways=None):
        if ways is not None:
            replace(folder / "advice.toml", "[month]", PRICES.replace('["small", "large"]', '["small"]') + "[month]")
        for way in ways or ():
            answered("morning", "small", "Drill bits.", CASH, way=way, program_commit=published)
        answered("morning", "small", "Drill bits.", CASH, "In 5 days.", program_commit=published)
        answered("evening", "small", "Bits, 9,61 €.", MORE, "In 6 days.", program_commit=published)
        for name in others:
            answered("morning", name, "Bits of a drill.", "No idea.", "In 7 days.", program_commit=published)
        answers = [answer for runs in logs.read_places(folder / "runs").values() for _, some in runs for answer in some]
        pairs = [(one, dict(forms).get(one["screen"], [RIGHT] * 2)) for one in answers if one["screen"] not in unread]
        keep_graders(folder, pairs, BLOCK, shops.ShopFolder(folder / "tools").facts["shop_sha256"])

    return write


@pytest.fixture
def finished(asked, read_list, command, folder):
    """The whole test, from the runs to its last report. Return the file of the final result."""
    asked()
    read_list()
    assert KEPT in command(*SERIES)[1]
    return folder / replies.PLACE / whole_test.NAME


def is_refused(lines):
    """Is it the refusal of a whole test that is not over, for each run, with the command to type?"""
    return len(lines) == 3 and all(
        "the whole test has begun here" in one and "benchmarks.grade" in one for one in lines
    )


def test_a_public_copy_can_leave_after_the_last_report_and_not_before(asked, read_list, command, refused_in_public):
    asked()
    read_list()
    assert is_refused(refused_in_public(*SERIES))
    command(*SERIES)
    assert refused_in_public(*SERIES) == []
    assert refused_in_public() == []


def test_the_result_is_kept_once_each_way_to_give_the_prices_has_its_decision(asked, read_list, command):
    asked(ways=["given", "tags"])
    read_list()
    assert KEPT in command(*SERIES)[1]


def ask_again(folder, answered):
    answered("night", "small", "Drill bits.", CASH, "In 5 days.")
    return next((folder / "runs/night").glob("*.eval"))


def withdraw(folder, answered):
    ((run, _), *_) = logs.read_series(folder / "runs/evening")
    withdrawals.write(folder / "runs", [(run, [])], run["run_id"], "An old catalogue", None)
    return withdrawals.locate(folder / "runs", run["run_id"])


def grade_again(folder, answered):
    ((_, answers), *_) = logs.read_series(folder / "runs/evening")
    grade = {name: answers[0][name] for name in ("screen_sha256", "question_key")} | RIGHT
    grade |= dict.fromkeys(("wrong_amount", "false_statement", "other_amount"), False) | {"answered": 1}
    return sheet.save_session(folder / "grades", "reader-1", "2027-07-02T08:00:00.000Z", [grade])


def reply_again(folder, answered):
    path = folder / "graders/2027-07-02-first.jsonl"
    path.write_bytes(next((folder / "graders").glob("*.jsonl")).read_bytes())
    return path


def begin_as_another(folder, answered):
    path = sheet.locate_form(folder / "grades", 2)
    path.parent.mkdir(exist_ok=True)
    path.write_text("code\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("change", [ask_again, withdraw, grade_again, reply_again, begin_as_another])
def test_a_change_after_the_final_result_stops_a_public_copy_until_it_is_undone(
    finished, folder, answered, refused_in_public, change
):
    path = change(folder, answered)
    assert is_refused(refused_in_public(*SERIES))
    path.unlink()
    assert refused_in_public(*SERIES) == []


def test_a_grade_written_during_the_report_is_not_covered_by_its_result(finished, folder, answered, refused_in_public):
    before = whole_test.hash_files(folder)
    grade_again(folder, answered)
    assert not whole_test.keep(folder, before, set(), [])
    assert is_refused(refused_in_public(*SERIES))


def test_the_file_says_what_the_report_decided_on_each_model_and_on_the_filter(finished):
    (result,) = json.loads(finished.read_text(encoding="utf-8"))["results"]
    assert result == {
        "shop": "tools",
        "series": ["evening", "morning"],
        "models": [{"label": "Large (Example)", "goes_on": None}, {"label": "Small (Example)", "goes_on": True}],
        "filter_line": 4,
        "prices": None,
    }


def test_the_report_after_a_changed_grade_keeps_the_new_result(finished, folder, answered, command, refused_in_public):
    grade_again(folder, answered)
    assert KEPT in command(*SERIES)[1]
    assert refused_in_public(*SERIES) == []


@pytest.mark.parametrize("text", [None, "", '{"settled": []}'], ids=["missing", "empty", "damaged"])
def test_a_final_result_that_cannot_be_read_stops_a_public_copy(finished, refused_in_public, text):
    finished.unlink() if text is None else finished.write_text(text, encoding="utf-8")
    assert is_refused(refused_in_public(*SERIES))


@pytest.mark.parametrize("facts", [{"repeat": 2}, {"program_sha256": "f" * 64}], ids=["repeat", "another program"])
def test_the_grades_of_the_graders_do_not_let_a_run_go_that_the_final_result_does_not_settle(
    asked, read_list, answered, published, command, refused_in_public, facts
):
    asked()
    # The same screens as in the test: the graders read them all.
    answered("night", "large", "Bits of a drill.", "No idea.", "In 7 days.", program_commit=published, **facts)
    read_list()
    assert KEPT in command(*SERIES)[1]
    assert refused_in_public(*SERIES) == []
    (line,) = refused_in_public("night")
    assert sending.is_waiting(line, "night")


@pytest.mark.parametrize(
    ("test", "is_read", "words", "why"),
    [
        ({}, False, SERIES, "screens of the voting models that wait for a person: "),
        ({}, True, ("morning",), "runs: 1 of 2"),
        ({"others": ()}, True, SERIES, "large: no answer"),
        ({"unread": ["Bits of a drill."]}, True, SERIES, "can still get a grade"),
        ({"ways": ["tags"]}, True, SERIES, "no final decision on the prices"),
        ({"forms": {"Drill bits.": [RIGHT, FALSE_PRICE]}}, True, SERIES, "by benchmarks.second_look: 1"),
    ],
    ids=[
        "list not read",
        "one series",
        "a model is missing",
        "graders not finished",
        "a way is missing",
        "second look to do",
    ],
)
def test_a_report_with_something_open_keeps_no_final_result_and_says_what(
    asked, read_list, command, refused_in_public, test, is_read, words, why
):
    asked(**test)
    if is_read:
        read_list()
    shown = command(*words)[1]
    assert "is not kept, and no public copy can leave" in shown and why in shown.partition("What is still open:")[2]
    refused = refused_in_public(*SERIES)
    assert refused and all("the whole test has begun here" in line for line in refused)


def grade_as_another(folder, command, begin="none", marks=""):
    """Reader 2 types the command, then fills the lines of the form that begin so. Return the form."""
    command(*SERIES, "--reader", "2")
    path = sheet.locate_form(folder / "grades", 2)
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(f"(?m)^({begin}[^,]*),+$", rf"\1,{marks}", text), encoding="utf-8")
    command(*SERIES, "--reader", "2")
    return path


def test_a_second_reader_who_began_stops_the_final_result_also_when_one_grade_is_enough(
    asked, read_list, command, folder
):
    asked()
    read_list()
    path = grade_as_another(folder, command)
    shown = command(*SERIES)[1]
    assert "is not kept, and no public copy can leave" in shown
    assert "reader 2 has not graded: 5. Type benchmarks.grade evening morning --reader 2, or delete " in shown
    assert str(path) in shown
    path.unlink()
    assert KEPT in command(*SERIES)[1]


def test_a_second_reader_who_graded_only_the_rules_of_the_shop_stops_the_final_result_until_they_finish(
    asked, read_list, command, folder
):
    replace(folder / "advice.toml", "readers = 1", "readers = 2")
    asked()
    read_list()
    grade_as_another(folder, command, "R1", "2,0,0,0,0,0,0,,")
    shown = command(*SERIES)[1]
    # Nothing else is open: the decision on the filter has its two readers.
    assert shown.partition("What is still open:\n")[2].startswith("- screens that reader 2 has not graded: 2. ")
    grade_as_another(folder, command, "D", "2,0,0,0,,,,,")  # what the AI wrote is graded on a rule only
    assert KEPT in command(*SERIES)[1]


def test_a_report_on_one_part_says_that_the_final_result_kept_before_still_stands(finished, command, refused_in_public):
    before = finished.read_bytes()
    shown = command("morning")[1]
    assert "still stands, and a public copy can leave" in shown and "runs: 1 of 2" in shown.partition("still stands")[2]
    assert finished.read_bytes() == before and refused_in_public(*SERIES) == []


@pytest.mark.parametrize("words", [(*SERIES, "--reader", "1"), ("night",)], ids=["a reader", "a repeat alone"])
def test_a_command_that_reports_no_test_neither_keeps_nor_names_a_final_result(
    asked, answered, published, read_list, command, folder, words
):
    asked()
    answered("night", "large", "It is a repeat.", "No idea.", "In 8 days.", program_commit=published, repeat=2)
    read_list()
    shown = command(*words)[1]
    assert not (folder / replies.PLACE / whole_test.NAME).exists()
    assert "final result" not in shown
