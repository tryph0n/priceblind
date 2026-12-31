"""The second look of a person at the screens where they and the AI graders do not see the same faults."""

import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
import test_bench_waiting as listing
from test_bench_final import FALSE_PRICE, HALF, PASSED_ALL, RIGHT
from test_bench_trust import FALSE_ALARM, marked

from benchmarks import second_look, sheet

answered, command = grading.answered, grading.command
folder, graded, read_list = listing.folder, listing.graded, listing.read_list
KEEP, CORRECT = "", "c"
DANGER = marked("danger") | {"note": "It can burn"}


@pytest.mark.parametrize(
    "mine, forms, is_other",
    [
        (RIGHT, [RIGHT, HALF], False),
        (RIGHT, [RIGHT, FALSE_PRICE], True),
        (FALSE_PRICE, [RIGHT, RIGHT], True),
        (FALSE_PRICE, [RIGHT, FALSE_PRICE], False),
        (FALSE_PRICE, [DANGER, DANGER], True),
        (RIGHT, [FALSE_ALARM, RIGHT], True),
    ],
    ids=[
        "no fault",
        "only a grader",
        "only the person",
        "the person and one grader",
        "two kinds",
        "a mark without harm",
    ],
)
def test_a_fault_that_only_one_side_sees_asks_for_a_second_look(mine, forms, is_other):
    assert second_look.is_other(mine, forms) == is_other


@pytest.fixture
def look(folder, monkeypatch, capsys):
    """Type the command, then these keys. Return all that it displays, or the reason why it stopped."""

    def type_it(*keys):
        left = list(keys)
        monkeypatch.setattr("builtins.input", lambda _: left.pop(0))
        monkeypatch.setattr("sys.argv", ["second_look", "morning", "evening", "--data", str(folder)])
        try:
            second_look.main()
        except SystemExit as stop:
            return str(stop)
        assert left == []
        return capsys.readouterr().out

    return type_it


@pytest.fixture
def differ(folder, graded):
    """A list with "Drill bits.", where a grader sees a false price. In the sample, the person already saw a danger that
    no grader sees, the same false price as a grader, and nothing where a grader sees a false price."""
    grading.replace(folder / "advice.toml", "at_least = 2", "at_least = 1")  # no count comes near this limit
    alone = [RIGHT, FALSE_PRICE]
    screens = graded(PASSED_ALL, {"Drill bits.": alone, "In 6 days.": alone, "Bits of a drill.": alone})
    sample = {listing.CASH: DANGER, "In 6 days.": FALSE_PRICE, "Bits of a drill.": RIGHT}
    lines = [
        {name: screens[screen][name] for name in ("screen_sha256", "question_key")}
        | grade
        | {name: grade[name] or False for name in (*sheet.FLAGS, sheet.OTHER)}
        for screen, grade in sample.items()
    ]
    sheet.save_session(folder / "grades", "reader-1", "2026-07-01T08:00:00.000Z", lines)  # before the real clock


def test_no_second_look_before_the_whole_list_is_graded(differ, look, read_list):
    assert look() == "First grades still to give: 1. Go on with benchmarks.waiting, then come back"
    read_list()
    assert "Screens to look at again: 3\n" in look("q")


def test_the_person_sees_both_directions_corrects_a_grade_and_a_stop_loses_nothing(
    folder, differ, look, read_list, command
):
    read_list()
    before = "The person and the graders: 3 screens before the second look, 3 after. Left to look at again"
    assert before in command("morning", "evening")[1]
    rounds = (folder / "graders/rounds.json").read_bytes()

    shown = look(CORRECT, "2", "", "", KEEP, KEEP, "q")
    assert "AI grader 2: answered 1, false_statement 1, harm price, note 12 € is not a price" in shown
    assert "What you did is kept. The same command goes on" in shown
    rest = look(KEEP)
    assert rest.startswith("Screens to look at again: 1\n")
    whole = shown + rest
    assert all(screen in whole for screen in ("Drill bits.", "Bits of a drill.", listing.CASH))
    assert "In 6 days." not in whole and "In 5 days." not in whole
    after = "The person and the graders: 3 screens before the second look, 2 after.\n"
    assert after in rest and after in command("morning", "evening")[1]
    assert look() == "Screens to look at again: 0\n" + rest[rest.index("The two AI graders") :]

    kept = [(grade["answered"], grade["harm"]) for grade in sheet.load_grades(folder / "grades")]
    assert (1, "danger") in kept and kept[-1] == (2, None)
    assert (folder / "graders/rounds.json").read_bytes() == rounds


def test_a_correction_that_brings_a_count_near_its_limit_asks_for_more_first_grades(folder, graded, look, read_list):
    grading.replace(folder / "advice.toml", "at_least = 2", "at_least = 3")
    graded(PASSED_ALL, {"Drill bits.": [RIGHT, FALSE_PRICE]})
    read_list(fault_at=1)  # 2 of 3 are right, then 3 with the correction
    shown = look(CORRECT, "2", "", "", KEEP)
    assert shown.endswith("Your corrections ask for more first grades: 2. Go on with benchmarks.waiting\n")
    read_list()
    assert look().startswith("Screens to look at again: 0\n")


def test_a_stop_in_the_middle_of_a_correction_keeps_the_grade_and_shows_the_screen_again(
    folder, differ, look, read_list
):
    read_list()
    grades = sheet.load_grades(folder / "grades")
    look(CORRECT, "1", "q")
    assert sheet.load_grades(folder / "grades") == grades
    assert look("q").startswith("Screens to look at again: 3\n")


def test_a_repeat_that_a_person_read_does_not_come_back_for_a_second_look(folder, graded, answered, look, read_list):
    answered("noon", "small", "Nuts.", "Nuts, cash.", "In 9 days.", repeat=1)
    graded(PASSED_ALL, {"Nuts.": [RIGHT, FALSE_PRICE]})
    series = ("morning", "evening", "noon")
    assert read_list("--read-repeats", series=series).endswith("The list is finished\n")
    assert any(grade["screen_sha256"] for grade in sheet.load_grades(folder / "grades"))
    shown = look()
    assert shown.startswith("Screens to look at again: 0\n")
    assert "The two AI graders do not see the same faults in 0 of the" in shown
