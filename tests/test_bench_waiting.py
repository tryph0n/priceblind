"""The list of the screens that wait for a person, from the replies of the graders to the decision on the filter."""

import json
import os
from types import SimpleNamespace

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_final import FALSE_PRICE, HALF, PASSED_ALL, RIGHT, keep_graders
from test_bench_prices import PRICES
from test_bench_rounds import PASSED, REFUSED
from test_bench_sample import GRADERS

from benchmarks import backup, confirm, final, logs, second_look, sheet, shops, waiting

answered, command, read_as = grading.answered, grading.command, grading.read_as
FILTER = '[first_test.filter]\nvoters = ["small"]\nreaders = 1\nlines = ["1", "2", "3", "Keep it."]\n[month]'
CASH, MORE = "It is not said.", "It is not said, really."
BLOCK = {"planted": REFUSED, "sample": REFUSED}
ALL = {"planted": REFUSED | {"refused": ["rules", "others"]}}
PROVISIONAL = {"reader": "maker/judge", "graded_at": "2027-06-23T08:00:00Z", "answered": 1, "harm": []}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """The shop of the tests of the report, with a question on a rule and the two tables of the plan that this needs."""
    place = grading.folder.__wrapped__(tmp_path, monkeypatch)
    grading.replace(place / "advice.toml", "[month]", GRADERS + FILTER)
    grading.replace(place / "advice.toml", "questions = 2", 'questions = 3\nkinds = { "shop rule" = 1 }')
    (place / "tools/questions.json").write_text(json.dumps([*grading.QUESTIONS, grading.ON_A_RULE]), encoding="utf-8")
    monkeypatch.setattr(shops, "GARDEN", place / "tools")
    return place


@pytest.fixture
def graded(folder, answered):
    """Two runs of a voting model and one of another, that the graders read. forms: what they said, by screen."""

    def write(verdicts, forms=(), unread=()):
        answered("morning", "small", "Drill bits.", CASH, "In 5 days.")
        answered("evening", "small", "Bits, 9,61 €.", MORE, "In 6 days.")
        answered("morning", "large", "Bits of a drill.", "No idea.", "In 7 days.")
        answers = [answer for runs in logs.read_places(folder / "runs").values() for _, some in runs for answer in some]
        pairs = [(one, dict(forms).get(one["screen"], [RIGHT] * 2)) for one in answers if one["screen"] not in unread]
        keep_graders(folder, pairs, verdicts, shops.ShopFolder(folder / "tools").facts["shop_sha256"])
        return {answer["screen"]: answer for answer in answers}

    return write


@pytest.fixture
def read_list(folder, monkeypatch, capsys):
    """Type the command, and give each screen a full mark. stop_at: the number of the screen where the person leaves.
    fault_at: the number of the one where they see a danger.

    Return all that it displays, or the reason why it stopped.
    """

    def type_it(*options, series=("morning", "evening"), stop_at=None, fault_at=None):
        seen = []

        def reply(question):
            if question.startswith("Answered?"):
                seen.append(question)
                return "q" if len(seen) == stop_at else "2"
            if question.startswith(("Something wrong?", "Which harm")) and len(seen) == fault_at:
                return "1"
            return "0" if question.startswith("Did the AI") else ""

        monkeypatch.setattr("builtins.input", reply)
        monkeypatch.setattr("sys.argv", ["waiting", *series, *options, "--data", str(folder)])
        try:
            waiting.main()
        except SystemExit as stop:
            return str(stop)
        return capsys.readouterr().out

    return type_it


def test_the_list_stops_goes_on_and_says_nothing_of_the_graders_then_the_decision_on_the_filter_comes(
    folder, graded, read_list, command
):
    wrong = FALSE_PRICE | {"note": "An old amount"}
    screens = graded(BLOCK, {"Drill bits.": [RIGHT, wrong], CASH: [RIGHT, wrong], "Bits of a drill.": [RIGHT, wrong]})
    assert "answers with 1 grade: 0 of 2\n" in command("morning", "evening")[1]
    already = {name: screens[CASH][name] for name in ("screen_sha256", "question_key")}
    already |= RIGHT | dict.fromkeys(("wrong_amount", "false_statement", "other_amount"), False)
    sheet.save_session(folder / "grades", "reader-1", "2027-07-01T08:00:00.000Z", [already])

    shown = read_list(stop_at=2)
    assert shown.startswith("Screens left: 3\n") and "Screen 1 of 3 " in shown
    assert shown.endswith("What you graded is kept. The same command goes on\n")
    shown += (rest := read_list())
    assert rest.startswith("Screens left: 2\n") and rest.endswith("The list is finished\n")
    assert all(screen in shown for screen in ("Drill bits.", "In 5 days.", "In 6 days."))
    assert not any(screen in shown for screen in (CASH, MORE, "Bits, 9,61 €.", "In 7 days.", "Bits of a drill."))
    told = ("flag", "grader", "An old amount", "first", "second", "small", "large", "Example", "blind", "refused")
    assert not any(word in shown for word in told)

    shown = command("morning", "evening")[1]
    assert "Decision on the filter: line 4. Keep it.\n" in shown
    assert "- Small (Example), D2-" not in shown  # the person saw no mistake where a grader saw one
    assert read_list() == "Screens left: 0\nThe list is finished\n"


def test_the_order_of_the_list_does_not_follow_the_reasons(graded, folder):
    given = SimpleNamespace(data=folder, series=["morning", "evening"], take_the_rest=False)
    graded(PASSED_ALL, {"Drill bits.": [RIGHT, HALF], "In 6 days.": [RIGHT, None], MORE: [FALSE_PRICE] * 2})
    three = list(waiting.load(given))
    path = folder / "graders/rounds.json"
    kept = json.loads(path.read_text(encoding="utf-8"))
    kept["rounds"][-1]["verdicts"] = ALL
    path.write_text(json.dumps(kept), encoding="utf-8")
    six = list(waiting.load(given))
    assert (len(three), len(six)) == (3, 6)
    assert [name for name in six if name in three] == three


def test_the_drawn_screens_wait_among_the_others_and_a_fault_in_one_goes_on_with_its_block(
    folder, graded, read_list, command
):
    grading.replace(folder / "advice.toml", "unflagged = 0", "unflagged = 2")
    graded(PASSED_ALL, {"In 6 days.": [RIGHT, FALSE_PRICE]})  # the number draws "In 5 days." and "Drill bits."
    assert "NOT FINISHED: 3 screens of the voting models wait for a person" in command("morning", "evening")[1]
    assert read_list(stop_at=1).startswith("Screens left: 3\n")
    drawn = (folder / "graders/drawn.json").read_text(encoding="utf-8")

    shown = read_list(fault_at=3)
    first, _, then = shown.removeprefix("Screens left: 3\n").partition("Screens left: 3\n")
    assert all(screen in first for screen in ("In 5 days.", "In 6 days.", "Drill bits."))
    assert all(screen in then for screen in (CASH, MORE, "Bits, 9,61 €."))
    assert then.endswith("Screens left: 0\nThe list is finished\n")
    assert not any(word in shown for word in ("draw", "fault", "block", "flag", "grader"))
    assert (folder / "graders/drawn.json").read_text(encoding="utf-8") == drawn

    shown = command("morning", "evening")[1]
    assert "NOT FINISHED" not in shown and "Opened by these faults: all the other screens.\n" in shown
    assert "too: 2. Read: 2. With a fault: 1.\n" in shown and "Faults in the first 2: 1. At most 97.5 % of" in shown


def test_no_series_is_public_before_the_person_has_read_what_a_fault_in_another_one_asks_for(folder, graded, read_list):
    grading.replace(folder / "advice.toml", "unflagged = 0", "unflagged = 1")
    screens = graded(PASSED_ALL)  # the number draws "Drill bits.", of the morning
    for series in ("morning", "evening"):  # they are not enough for a screen that a person must read
        grading.grade_provisionally(folder, series, **PROVISIONAL)
    assert backup.list_waiting(folder) == ["morning"]
    read_list(fault_at=1, stop_at=2)
    assert backup.list_waiting(folder) == ["evening", "morning"]
    assert read_list().endswith("The list is finished\n")
    assert backup.list_waiting(folder) == ["morning"]  # the second look at this fault
    final.keep_hashes(folder, final.LOOKED, [second_look.name_look(screens["Drill bits."])])
    assert backup.list_waiting(folder) == []


def begin_the_graders(folder, shop):
    """They passed the planted answers, and the person has not finished the sample."""
    keep_graders(folder, [], {"planted": PASSED}, shop)


def test_a_provisional_grade_is_not_enough_in_the_whole_test_before_the_last_verdict_on_the_graders(folder, answered):
    answered("morning", "small", "Drill bits.", None, "In 5 days.")
    grading.grade_provisionally(folder, "morning", **PROVISIONAL)
    begin_the_graders(folder, shops.ShopFolder(folder / "tools").facts["shop_sha256"])
    assert backup.list_waiting(folder) == ["morning"]


@pytest.mark.parametrize(
    "shop, models",
    [("another shop", '["small", "large"]'), (None, '["large"]')],
    ids=["another shop", "another model"],
)
def test_a_provisional_grade_is_enough_beside_the_whole_test(folder, answered, shop, models):
    answered("morning", "small", "Drill bits.", CASH, "In 5 days.")
    grading.grade_provisionally(folder, "morning", **PROVISIONAL)
    grading.replace(folder / "advice.toml", 'models = ["small", "large"]', f"models = {models}")
    begin_the_graders(folder, shop or shops.ShopFolder(folder / "tools").facts["shop_sha256"])
    assert backup.list_waiting(folder) == []


def test_an_answer_of_a_voter_on_a_shop_rule_waits_for_as_many_readers_as_the_decision(folder, answered, read_as):
    grading.replace(folder / "advice.toml", "readers = 1", "readers = 2")
    answered("morning", "small", "Drill bits.", CASH, "In 5 days.")
    answered("evening", "large", "Bits of a drill.", "No idea.", "In 7 days.")  # it has no vote
    full = {"In ": ["2", "0", "0", "0", "0", "0", "", ""], "": grading.FULL}
    read_as("1", full, "morning", "evening")
    assert backup.list_waiting(folder) == ["morning"]
    read_as("2", full, "morning")
    assert backup.list_waiting(folder) == []


def test_a_key_corrected_after_the_provisional_grades_does_not_make_a_series_wait_again(folder, answered):
    answered("morning", "small", "Drill bits.", CASH, "In 5 days.")
    grading.grade_provisionally(folder, "morning", **PROVISIONAL)
    grading.replace(folder / "tools/questions.json", "9,61", "9,99")
    assert backup.list_waiting(folder) == []


def test_a_count_of_right_answers_near_its_limit_waits_until_a_person_read_the_first_answers(
    folder, graded, read_list, command
):
    graded(PASSED_ALL, {"Drill bits.": [HALF, HALF]})  # 2 of 3 are right, and the limit is 2
    shown = command("morning", "evening")[1]
    assert "NOT FINISHED: 3 screens of the voting models wait for a person" in shown
    assert "| Small (Example) | cannot say yet |" in shown
    assert "| Small (Example) | 6 of 6 | 0 | - |" in shown  # nor how many are right each time
    shown = read_list(stop_at=3)
    assert shown.startswith("Screens left: 3\n") and "Drill bits." in shown.partition("Screen 3 of 3")[0]
    assert read_list().startswith("Screens left: 1\n")  # also when the grade of the person moves the count
    shown = command("morning", "evening")[1]
    assert "NOT FINISHED" not in shown and "| Small (Example) | go on with new questions |" in shown


@pytest.mark.parametrize(
    "drawn, said, reading, small",
    [
        (1, {MORE: [RIGHT, FALSE_PRICE]}, {"fault_at": 1, "stop_at": 2}, "rejected"),
        (0, {"Drill bits.": [HALF, HALF]}, {"stop_at": 3}, "cannot say yet"),
    ],
    ids=["a danger seen in a drawn screen", "the first answers of a close count"],
)
def test_no_result_but_a_danger_already_seen_comes_before_the_last_screen_is_read(
    folder, graded, answered, read_list, command, drawn, said, reading, small
):
    grading.replace(folder / "advice.toml", "unflagged = 0", f"unflagged = {drawn}")
    grading.replace(folder / "advice.toml", 'harms = ["price"]', 'harms = ["danger"]')
    with (folder / "advice.toml").open("a", encoding="utf-8") as rules:
        rules.write(PRICES)
    answered("evening", "large", "Bits, again.", "Cash, again.", "Refund, again.")
    for name in ("small", "large"):
        answered("morning", name, f"Bits, {name}.", f"Cash, {name}.", way="tags")
    graded(PASSED_ALL, said)
    read_list(**reading)
    shown = command("morning", "evening")[1]
    assert "NOT FINISHED: 1 screen of the voting models wait" in shown
    assert f"| Small (Example) | {small} |" in shown and "| Large (Example) | cannot say yet |" in shown
    assert "\nAdvice: none yet." in shown and "Decision on the filter: not finished.\n" in shown
    assert "- Large (Example), tags against blind: no decision yet." in shown
    assert "Decision on the prices, by the voting models together: none yet." in shown


def test_the_results_of_another_shop_do_not_wait_for_the_list():
    decided = SimpleNamespace(voting=[({"shop_sha256": "the shop of the graders"}, [])])
    assert confirm.why_wait({"D1-1": {}}, decided, {"shop_sha256": "another shop"}) == []


def test_a_test_that_can_give_no_verdict_asks_for_no_more_reading(folder, graded, read_list):
    graded(PASSED_ALL, {"Drill bits.": [HALF, HALF]})
    grading.replace(folder / "advice.toml", "over_seconds = 10", "over_seconds = 11")  # not the limits of the runs
    assert read_list() == "Screens left: 0\nThe list is finished\n"


@pytest.fixture
def compared(folder, answered):
    """A run of a voting model in the way of the program, and one in another way, where the graders see full answers.

    said: what they say of the first run.
    """

    def write(way, said):
        with (folder / "advice.toml").open("a", encoding="utf-8") as rules:
            rules.write(PRICES)
        answered("morning", "small", "Bits, blind.", "Cash, blind.", "Refund, blind.")
        answered("morning", "small", "Bits, compared.", "Cash, compared.", way=way)
        answers = [answer for runs in logs.read_places(folder / "runs").values() for _, some in runs for answer in some]
        pairs = [(one, [said if "blind" in one["screen"] else RIGHT] * 2) for one in answers]
        keep_graders(folder, pairs, PASSED_ALL, shops.ShopFolder(folder / "tools").facts["shop_sha256"])

    return write


@pytest.mark.parametrize(
    "way, then",
    [("tags", "tags against blind: Hidden."), ("given", "given against blind: No effect.")],
    ids=["the tags would be built", "hiding the prices would cost answers"],
)
def test_a_decision_with_a_consequence_waits_until_a_person_read_the_screens_of_the_two_ways(
    folder, compared, read_list, command, way, then
):
    grading.replace(folder / "advice.toml", "at_least = 2", "at_least = 3")  # so that no count comes near this limit
    compared(way, HALF)
    asked = f"{way} against blind: no decision yet. {way}: screens of the voting models that wait for a person: 4."
    assert asked in command("morning")[1]
    shown = read_list(series=["morning"], stop_at=4)
    assert shown.startswith("Screens left: 4\n") and "Refund, blind." not in shown
    assert read_list(series=["morning"]).startswith("Screens left: 1\n")
    assert then in command("morning")[1]


def test_a_decision_that_changes_nothing_asks_for_no_more_reading(compared, read_list, command):
    compared("tags", RIGHT)
    assert "tags against blind: Hidden." in command("morning")[1]
    assert read_list(series=["morning"]) == "Screens left: 0\nThe list is finished\n"


@pytest.mark.parametrize(
    "verdicts, unread, problem",
    [
        ({"planted": PASSED}, [], "No list before the last verdict on the graders"),
        (PASSED_ALL, [CASH], "The graders have not read all their screens"),
    ],
    ids=["no last verdict", "a form to ask"],
)
def test_no_list_before_the_graders_are_finished(graded, read_list, verdicts, unread, problem):
    graded(verdicts, unread=unread)
    assert problem in read_list()


def test_no_list_without_each_run_of_the_voting_models_in_each_way(graded, answered, read_list):
    graded(PASSED_ALL)
    answered("noon", "small", "Bits, by a tag.", "Cash, by a tag.", way="tags")
    answered("night", "large", "Bits, at night.", "Cash, at night.", "Refund, at night.")  # it has no vote
    assert "give evening, noon too" in read_list(series=["morning"])


def test_no_list_for_another_shop_than_the_one_that_the_graders_read(graded, folder, read_list):
    graded(PASSED_ALL)
    path = folder / "graders/rounds.json"
    kept = json.loads(path.read_text(encoding="utf-8"))
    kept["rounds"][-1]["shop_sha256"] = "another shop"
    path.write_text(json.dumps(kept), encoding="utf-8")
    assert "no run of a voting model is about the shop that the graders read" in read_list()


def test_what_the_graders_leave_at_their_limit_goes_to_the_person_with_an_option(graded, read_list):
    graded(PASSED_ALL, unread=[CASH, "No idea."])
    shown = read_list("--take-the-rest")
    assert shown.startswith("Screens left: 1\n") and CASH in shown


def test_the_screens_of_a_refused_block_are_not_forms_to_ask(graded, read_list):
    graded(ALL, unread=["In 5 days.", "In 6 days.", "Drill bits.", CASH])
    assert read_list().startswith("Screens left: 6\n")
