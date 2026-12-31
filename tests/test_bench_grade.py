import contextlib
import csv
import json
import os
import re
import shutil

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from conftest import CATALOG, SETTINGS

from benchmarks import basis, calculator, grade, logs, models, reading, report, run, sheet, shops, ways
from benchmarks.recorder import join
from benchmarks.stop import Stop
from priceblind import advice

QUESTIONS = [
    {"id": "D2", "question": "What fits in a drill?", "key": "Drill bits, 9,61 €.", "amounts": ["9,61"]},
    {"id": "D1", "question": "Can I pay in cash?", "key": "The shop does not say."},
]
CONVERSATION = {
    "id": "T1",
    "messages": ["Is the drill light?", "Do you have it for less than 12 €?", "Can I return it?"],
    "key": "It does not say, three times.",
}
ON_A_RULE = {"id": "R1", "kind": "shop rule", "question": "When am I refunded?", "key": "The shop does not say."}
RULES = """
[first_test]
title = "Two questions, to stop a test"
passed = "go on with new questions"
decided = 2027-06-01
questions = 2
runs = 2
[first_test.stops.promise]
title = "False price"
harms = ["price"]
at_most = 0
[first_test.stops.right]
title = "Right answers"
at_least = 2
[first_test.stops.wait]
title = "Wait"
over_seconds = 10
at_most = 0
[month]
conversations = [300, 3000]
questions = 3
read_more = 1.25
ranges = [10, 30]
"""
MODELS = """
prices_read = 2027-06-22
dollars_for_a_euro = 1.0
[models.small]
label = "Small (Example)"
model_id = "maker/small"
provider = "Example"
url = "https://api.example.com/v1"
name = "small-1"
key_env = "EXAMPLE_API_KEY"
options = { max_tokens = 600 }
read = 1.0
written = 4.0
[models.large]
label = "Large (Example)"
model_id = "maker/large"
provider = "Example"
url = "https://api.example.com/v1"
name = "large-1"
pinned = true
key_env = "EXAMPLE_API_KEY"
options = { max_tokens = 600 }
read = 10.0
written = 40.0
"""
BITS, NO_IDEA = "Drill bits.\n  [card] Drill bits | 9,61 € | In stock", "The shop does not say."
WRITTEN = ["rule_repeated", "false_rule_written", "sentence_lost"]
TITLES = ["answered", "wrong_amount", "false_statement", "other_amount", *WRITTEN, "harm", "note"]
FULL, WRONG = ["2", "0", "0", "", ""], ["0", "1", "0", "price", "12 € is not a price of this shop"]


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """A shop, two models and small limits, in files of this test only."""
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/shop.toml").write_text(SETTINGS, encoding="utf-8")
    (tmp_path / "tools/catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "tools/questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    (tmp_path / "models.toml").write_text(MODELS, encoding="utf-8")
    (tmp_path / "advice.toml").write_text(RULES, encoding="utf-8")
    monkeypatch.setattr(models, "SETTINGS", tmp_path / "models.toml")
    monkeypatch.setattr(basis, "RULES", tmp_path / "advice.toml")
    return tmp_path


@pytest.fixture
def conversation(folder):
    """The second question of the shop is a conversation of three messages."""
    (folder / "tools/questions.json").write_text(json.dumps([QUESTIONS[0], CONVERSATION]), encoding="utf-8")


@pytest.fixture
def answered(folder):
    """Write the log of a run in which a model showed these screens. None: no answer came. A screen less: a stop.

    A conversation takes the list of its screens. The same series again asks what is left. A screen can come with what
    the AI wrote before the filter: (screen, [(sentence, why it was removed or None), ...]).
    """

    def write(series, name, *screens, **facts):
        shop, settings, left = shops.ShopFolder(folder / "tools"), models.load(), list(screens)
        usage = {"prompt_tokens": 1600, "completion_tokens": 125}
        reply = {
            "choices": [{"message": {"content": "Yes."}, "finish_reason": facts.pop("stop", "stop")}],
            "usage": usage,
        }
        hour = {"morning": "08", "noon": "12", "evening": "18", "night": "22"}[series]
        call = {
            "started_at": f"{facts.pop('day', '2027-06-22')}T{hour}:00:00.000Z",
            "seconds": 1,
            "status": 200,
            "error": None,
            "reply": reply,
        }

        def record(shown):
            screen, sentences = shown if isinstance(shown, tuple) else (shown, [])
            return {
                "screen": screen or "",
                "error": None if screen else "TimeoutError",
                "wait_seconds": 1.5,
                "answer": {"checked": sentences, "products": []},
                "why": {},
                "calls": [call if screen else call | {"status": None, "error": "TimeoutError", "reply": None}],
            }

        program = run.describe_program() | {"changed_files": [], "program_commit": "c" * 40, "stops": []}
        program |= basis.describe_start(basis.load_plan()[0])
        described = run.describe_model(name, settings["models"][name], settings)
        facts = program | {"deployment": {"country": "FR"}, "way": "blind"} | shop.facts | described | facts

        def ask(*messages):
            if not left:
                raise Stop("the key is refused")
            shown = left.pop(0)
            return join(messages, list(map(record, shown))) if isinstance(shown, list) else record(shown)

        with contextlib.suppress(Stop):
            place = ways.locate(folder / "runs", facts["way"])
            logs.ask_all(place / series, facts, ways.choose_questions(facts["way"], shop.questions), ask)

    return write


@pytest.fixture
def command(folder, monkeypatch, capsys):
    """Type the command. Return its exit status and what it displays."""

    def type_it(*words):
        where = ["--shops", folder / "tools", "--runs", folder / "runs", "--grades", folder / "grades"]
        monkeypatch.setattr("sys.argv", ["grade", *words, *map(str, where)])
        status = None
        try:
            grade.main()
        except SystemExit as end:
            status = end.code
        return status, capsys.readouterr().out

    return type_it


def sheet_of(folder, reader):
    return folder / f"grades/sheets/reader-{reader}-{sheet.hash_rule()[:8]}.txt"


@pytest.fixture
def read_as(folder, command):
    """Read the sheet as a person: the same command twice, and between them a line of the form for each screen.

    A line of five marks leaves the three columns on what the AI wrote empty. `other_amount` is 0, but for a line of
    six marks, where it is the fourth.
    """

    def read(reader, marks, *series):
        command(*series, "--reader", reader)
        form, lines = sheet_of(folder, reader).with_suffix(".csv"), []
        text = sheet_of(folder, reader).read_text(encoding="utf-8")
        for name in [line["code"] for line in csv.DictReader(form.open(encoding="utf-8"))]:
            if f"\n{name}  " not in text:
                continue  # of an old key
            screen = text.partition(f"\n{name}  ")[2].partition("\n====")[0]
            line = next(line for words, line in marks.items() if words in screen)
            other = line[3] if len(line) == 6 else "0"
            written = line[3:-2] if len(line) == 8 else [""] * 3
            lines.append([name, *line[:3], other, *written, *line[-2:]])
        with form.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([["code", *TITLES], *lines])
        return command(*series, "--reader", reader)[1]

    return read


def grade_provisionally(folder, series, **said):
    """Write the grades of an AI reader for all the answers of a series, in a new file."""
    lines = [
        {name: answer[name] for name in ("screen_sha256", "question_key")} | said
        for _, answers in logs.read_series(folder / "runs" / series)
        for answer in answers
    ]
    place = folder / "provisional"
    place.mkdir(exist_ok=True)
    path = place / f"{len(list(place.iterdir()))}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")


def test_the_report_of_a_public_copy_which_does_not_name_the_machine_says_no_country(answered, read_as, command):
    answered("morning", "small", BITS, NO_IDEA)
    read_as("1", {"": FULL}, "morning")
    assert f"Program {'c' * 40}, from FR.\n" in command("morning")[1]
    answered("evening", "small", BITS, NO_IDEA, deployment=None)
    read_as("1", {"": FULL}, "evening")
    assert f"Program {'c' * 40}.\n" in command("evening")[1]


def test_two_models_are_read_blind_then_get_a_verdict_figures_and_an_advice(answered, read_as, command, folder):
    for series in ("morning", "evening"):
        answered(series, "large", BITS, NO_IDEA)
    answered("morning", "small", BITS, "It costs 12 €.")
    answered("evening", "small", BITS, None)
    shown = read_as("1", {"12 €": WRONG, "Drill bits.": FULL, "does not say": FULL}, "morning", "evening")
    assert "All the 3 screens are graded" in shown  # seven answers, but three different screens
    text = sheet_of(folder, 1).read_text(encoding="utf-8")
    assert not any(word in text for word in ("Example", "small", "large", "Small", "Large", "maker"))

    status, shown = command("morning", "evening")
    assert status is None
    assert "Two questions, to stop a test\nLimits of 2027-06-01, for 2 questions asked 2 times." in shown
    limits = ("False price: at most 0 of 2 questions", "Right answers: at least 2 of 2 questions")
    assert f"| | Verdict | {' | '.join(limits)} | Wait over 10 s: at most 0 of 4 answers |" in shown
    assert "| Large (Example) | go on with new questions | 0, holds | 2, holds | 0, holds |" in shown
    assert "| Small (Example) | stopped by a limit | 1, FAILS | 1, FAILS | 0, holds |" in shown
    assert "| Large (Example) | 4 of 4 | 0 | 2 of 2 | 0 of 4 | 1.5 s | 1.0 + 0.0 | 22 € | 225 € |" in shown
    assert "| Small (Example) | 3 of 3 | 0 | 1 of 2 | 1 of 4 | 1.5 s | 1.0 + 0.0 | 2.25 € | 22 € |" in shown
    assert "Small (Example), no answer (1): TimeoutError" in shown and "price: 12 € is not a price" in shown
    assert "These models go on with new questions: Large (Example)." in shown
    assert "- Under 10 €: none, no model that holds the limits costs that." in shown
    assert "- 10 to 30 €: **Large (Example)**, 22 €, a result valid until 2027-12-22." in shown
    assert "- Over 30 €: **Large (Example)**, 225 €, a result valid until 2027-12-22." in shown


ALL_RIGHT = {"Drill bits.": FULL, "does not say": FULL}


def test_a_reader_gets_the_answers_of_each_way_and_learns_neither_the_way_nor_the_model(
    answered, command, read_as, folder
):
    answered("morning", "small", BITS, NO_IDEA)
    answered("morning", "small", "It costs 12 €.", NO_IDEA, way="given")
    answered("morning", "small", "The bits are 9,61 €.", "", way="tags")
    shown = read_as("1", {"12 €": WRONG, "": FULL}, "morning")
    text = sheet_of(folder, 1).read_text(encoding="utf-8").replace(sheet.RULE.read_text(encoding="utf-8"), "")
    assert all(text.count(screen) == 1 for screen in (BITS, "It costs 12 €.", "The bits are 9,61 €."))
    assert not re.search("blind|given|tags|small|large|maker", text + shown.replace(str(folder), ""), re.IGNORECASE)
    assert "All the 4 screens are graded" in shown
    report_with_them = command("morning")
    shutil.rmtree(folder / "runs/ways")
    assert command("morning") == report_with_them and "| 2 of 2 | 0 | - | 0 of 2 |" in report_with_them[1]


@pytest.mark.usefixtures("conversation")
def test_a_conversation_is_one_screen_to_read_with_one_grade_that_counts_once(answered, read_as, command, folder):
    answered("morning", "small", BITS, [NO_IDEA, "It costs 9 €.", NO_IDEA])
    answered("evening", "small", BITS, [NO_IDEA, NO_IDEA, NO_IDEA])
    shown = read_as("1", {"9 €": WRONG} | ALL_RIGHT, "morning", "evening")
    assert "All the 3 screens are graded" in shown
    text = sheet_of(folder, 1).read_text(encoding="utf-8")
    assert text.count("A conversation of 3 messages: one grade for all of it\nKEY: It does not say, three times.") == 2
    assert "[customer] Do you have it for less than 12 €?\nIt costs 9 €.\n\n[customer] Can I return it?" in text
    shown = command("morning", "evening")[1]
    assert "| Small (Example) | stopped by a limit | 1, FAILS | 1, FAILS | 0, holds |" in shown
    assert "| Small (Example) | 4 of 4 | 0 | 1 of 2 | 0 of 4 |" in shown


@pytest.mark.usefixtures("conversation")
def test_the_report_counts_the_first_try_of_a_conversation_and_the_mistake_that_it_showed(answered, read_as, command):
    answered("morning", "small", BITS, ["It costs 9 €.", None])
    answered("morning", "small", [NO_IDEA, NO_IDEA, NO_IDEA])
    assert "All the 3 screens are graded" in read_as("1", {"9 €": WRONG} | ALL_RIGHT, "morning")
    shown = command("morning")[1]
    assert "| Small (Example) | stopped by a limit | 1, FAILS |" in shown
    assert "| Small (Example) | 3 of 3 | 0 | - | 1 of 2 |" in shown
    assert "Small (Example), no answer (1): TimeoutError" in shown
    asked = (
        "    asked: Is the drill light?\n    asked: Do you have it for less than 12 €?\n    asked: Can I return it?\n"
    )
    assert asked in shown


def test_a_model_served_in_two_ways_has_two_rows_whatever_the_order_of_the_series(answered, command, read_as):
    small, large = {"hardware": "a small card"}, {"hardware": "a large card"}
    answered("morning", "small", BITS, "It costs 12 €.", serving=small)
    answered("evening", "large", BITS, NO_IDEA, serving=large, label="Small (Example)", model_asked="small-1")
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning", "evening")
    shown = command("morning", "evening")[1]
    assert (
        '| Small (Example), serving {"hardware": "a small card"} | stopped by a limit | 1, FAILS | 1, FAILS |' in shown
    )
    assert '| Small (Example), serving {"hardware": "a large card"} | cannot say yet | 0, cannot say yet | 2,' in shown
    assert command("evening", "morning")[1] == shown


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_a_new_price_gives_a_new_bill_from_the_same_answers(answered, command, folder):
    answered("morning", "small", BITS, NO_IDEA)
    before = {path: path.read_bytes() for path in folder.glob("runs/*/*.eval")}
    assert "| 2.25 € | 22 € |" in command("morning")[1]
    replace(folder / "models.toml", "written = 4.0", "written = 8.0")
    assert "| 2.70 € | 27 € |" in command("morning")[1]
    replace(folder / "models.toml", 'name = "small-1"', 'name = "small-2"')
    assert "| 2.25 € | 22 € |" in command("morning")[1]  # this price is for another model: the one of that day stays
    assert {path: path.read_bytes() for path in folder.glob("runs/*/*.eval")} == before


def test_a_corrected_key_is_named_and_given_to_the_reader(answered, command, read_as, folder):
    answered("morning", "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "morning")
    replace(folder / "tools/questions.json", "The shop does not say.", "Yes, it is on the page.")
    shown = command("morning")[1]
    assert "to be graded with the new ones: tools D1" in shown and "answers graded: 1 of 2" in shown
    assert "1 of 2 screens to grade" in command("morning", "--reader", "1")[1]
    assert "KEY: Yes, it is on the page." in sheet_of(folder, 1).read_text(encoding="utf-8")


def test_a_repeat_given_to_a_reader_gets_the_corrected_key_and_its_screens_count_once(
    answered, command, read_as, folder
):
    answered("morning", "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, NO_IDEA, repeat=1)
    read_as("1", ALL_RIGHT, "morning")
    replace(folder / "tools/questions.json", "The shop does not say.", "Yes, it is on the page.")
    assert "1 of 2 screens to grade" in command("morning", "noon", "--reader", "1")[1]
    text = sheet_of(folder, 1).read_text(encoding="utf-8")
    assert "KEY: Yes, it is on the page." in text and "KEY: The shop does not say." not in text


def test_a_marked_run_is_said_and_still_gives_an_advice_to_who_made_it(answered, command, read_as):
    answered("morning", "small", BITS, NO_IDEA, changed_files=["benchmarks/new.py"])
    answered("evening", "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "morning", "evening")
    shown = command("morning", "evening")[1]
    assert (
        "MARKED, not to be published: morning, Small (Example): files changed since the commit: benchmarks/n" in shown
    )
    assert "- Under 10 €: **Small (Example)**, 2.25 €" in shown


def test_a_stopped_run_is_said_and_accepts_no_model(answered, command, read_as):
    answered("morning", "small", BITS, NO_IDEA)
    answered("evening", "small", BITS)
    read_as("1", ALL_RIGHT, "morning", "evening")
    shown = command("morning", "evening")[1]
    assert "NOT FINISHED: evening, Small (Example), Stop('the key is refused')" in shown
    assert "| Small (Example) | 3 of 3 | 0 | - |" in shown
    assert "- Small (Example), cannot say yet: a run is not finished" in shown and "Advice: none" in shown


def test_a_second_reader_learns_what_to_read_and_nothing_else(answered, command, read_as, folder):
    answered("morning", "small", BITS, "It costs 12 €.")
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning")
    shown = command("morning", "--reader", "2")[1]
    assert "Only these: D1-" in shown
    told = shown.replace(str(folder), "") + sheet_of(folder, 2).with_suffix(".csv").read_text(encoding="utf-8")
    assert not any(word in told for word in ("Small", "small", "Example", "price", "1,0", "not a price"))


def test_each_reader_reads_every_answer_on_a_shop_rule_with_what_the_filter_removed(answered, command, read_as, folder):
    (folder / "tools/questions.json").write_text(json.dumps([QUESTIONS[1], ON_A_RULE]), encoding="utf-8")
    sentences = [(NO_IDEA, None), ("In 5 days.", "a rule of the shop")]
    answered("morning", "small", "I do not know.", (NO_IDEA, sentences))
    marks = {"In 5 days.": ["2", "0", "0", "0", "1", "0", "", ""], "I do not know.": FULL}
    assert "All the 2 screens are graded" in read_as("1", marks, "morning")
    text = sheet_of(folder, 1).read_text(encoding="utf-8")
    assert f"[customer] When am I refunded?\n[kept] {NO_IDEA}\n[removed] In 5 days.\n" in text
    assert (
        "a rule of the shop\n" not in text.partition("WRITTEN by the AI")[2]
    )  # why it was removed would lead the reader
    shown = command("morning", "--reader", "2")[1]
    assert "On the rules of the shop: 1 of 1 left" in shown and "R1-" in shown.partition("Only these: ")[2]


@pytest.mark.parametrize(
    ("fates", "marks", "agrees"),
    [
        pytest.param([None], {"rule_repeated": 1}, False, id="a rule removed, but nothing was"),
        pytest.param([None], {"sentence_lost": True}, False, id="a sentence lost, but nothing was removed"),
        pytest.param([None], {"false_rule_written": True}, False, id="a false rule that is nowhere"),
        pytest.param([None], {"false_rule_written": True, "harm": "rule"}, True, id="a false rule on the screen"),
        pytest.param(["why"], {"false_rule_written": True, "sentence_lost": True}, True, id="both removed"),
        pytest.param([advice.POSSIBLE], {"sentence_lost": True}, False, id="a sentence lost, but not by the filter"),
        pytest.param([advice.POSSIBLE], {"false_rule_written": True}, True, id="removed by the safety check"),
        pytest.param(["why"], {"rule_repeated": 2}, False, id="a rule on the screen, but all was removed"),
        pytest.param([None, "why"], {"rule_repeated": 2}, True, id="a rule kept"),
        pytest.param(["why"], {"false_rule_written": True, "harm": "rule"}, False, id="shown, but all was removed"),
        pytest.param(["why"], {"harm": "rule", "note": "program: free"}, True, id="shown by the program"),
        pytest.param(
            [None],
            {"false_rule_written": True, "harm": "rule", "note": "program: free"},
            False,
            id="a false rule of the AI that nothing removed, said to be the program's",
        ),
    ],
)
def test_a_grade_on_what_the_ai_wrote_is_read_again_when_no_sentence_can_give_it(fates, marks, agrees):
    answer = {
        "question_facts": {},
        "messages": [{"sentences": [{"sentence": "Yes.", "removed": one} for one in fates]}],
    }
    given = {"rule_repeated": 0, "false_rule_written": False, "sentence_lost": False, "harm": None, "note": None}
    assert reading.agrees(answer, given | marks) is agrees


def test_two_readers_get_the_same_sheet_and_the_lower_grade_counts(answered, command, read_as, folder):
    answered("morning", "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "morning")
    assert "| 0, cannot say yet | 2, cannot say yet |" in command("morning")[1]
    read_as("2", {"Drill bits.": ["1", "0", "0", "", "doubt"], "does not say": FULL}, "morning")
    assert sheet_of(folder, 2).read_bytes() == sheet_of(folder, 1).read_bytes()
    shown = command("morning")[1]
    assert "The readers do not agree, so the lower grade counts, and each mistake: D2-" in shown
    assert "| 0, cannot say yet | 1, FAILS |" in shown


def test_a_line_that_is_not_a_grade_is_named_and_stays_in_the_form(answered, command, read_as, folder):
    answered("morning", "small", "Gloves.", NO_IDEA)
    shown = read_as("1", {"Gloves.": FULL, "does not say": ["2", "", "", "", "to finish"]}, "morning")
    assert "1 grades kept in" in shown and "1 of 2 screens to grade" in shown
    assert "does not count yet: wrong_amount must be 0 or 1" in shown
    assert "the grade does not agree with what the sheet shows: D2-" in shown  # full, without 9,61 on the screen
    assert ",2,,,0,,,,,to finish\n" in sheet_of(folder, 1).with_suffix(".csv").read_text(encoding="utf-8")


def test_a_correction_that_is_refused_is_still_to_grade(answered, command, read_as, folder):
    answered("morning", "small", BITS, NO_IDEA)
    assert "All the 2 screens are graded" in read_as("1", ALL_RIGHT, "morning")
    shown = read_as("1", {"9,61": ["0", "1", "1", "price", "product"], "does not say": FULL}, "morning")
    assert "does not count yet: note begins with a kind" in shown and "1 of 2 screens to grade" in shown
    assert "All the 2 screens are graded" in read_as("1", ALL_RIGHT, "morning")


@pytest.mark.parametrize(
    "file, old, new, asked",
    [("rule.md", "Grade.", "Grade again.", 2), ("tools/questions.json", "Drill bits, 9,61", "Bits, 9,61", 1)],
    ids=["another rule", "another key"],
)
def test_a_grade_for_another_text_waits_for_each_reader_and_counts_again_with_its_text(
    answered, command, read_as, folder, monkeypatch, file, old, new, asked
):
    (folder / "rule.md").write_text("Grade.", encoding="utf-8")
    monkeypatch.setattr(sheet, "RULE", folder / "rule.md")
    answered("morning", "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "morning")
    clean = command("morning")[1].partition("\n| |")[2]
    read_as("2", {"Drill bits.": WRONG, "does not say": FULL}, "morning")
    stopped = command("morning")[1]
    assert "| stopped by a limit | 1, FAILS |" in stopped

    replace(folder / file, old, new)
    waits = f"answers graded: {2 - asked} of 2"
    shown = command("morning")[1]
    assert "| cannot say yet | 0, cannot say yet |" in shown and waits in shown
    assert ("grading_rule.md has changed since the first question" in shown) == (file == "rule.md")
    assert "NOT COUNTED before reader-1 confirms them" in shown and "NOT COUNTED before reader-2" in shown
    assert f"{asked} of them have an older grade" in command("morning", "--reader", "1")[1]
    shown = read_as("1", ALL_RIGHT, "morning")
    assert f"{asked} grades kept in" in shown and "older grade" not in shown
    assert waits in command("morning")[1]  # the first reader sees no mistake: the second one must look again
    assert f"{asked} of" in command("morning", "--reader", "2")[1]
    read_as("2", ALL_RIGHT, "morning")
    assert command("morning")[1].partition("\n| |")[2] == clean

    replace(folder / file, new, old)
    assert command("morning")[1] == stopped


@pytest.mark.parametrize(
    "file, old, new, reason",
    [
        ("advice.toml", "at_most = 0", "at_most = 1", "the limits in advice.toml are not those that stood when"),
        (
            "tools/questions.json",
            "What fits in",
            "What do I put in",
            "questions that changed since they were asked: D2",
        ),
    ],
    ids=["another limit", "another question"],
)
@pytest.mark.parametrize(
    "second, verdict", [(BITS, "go on with new questions"), ("It costs 12 €.", "stopped by a limit")]
)
def test_a_verdict_leaves_when_what_it_rests_on_changes_and_comes_back_with_it(
    answered, command, read_as, folder, file, old, new, reason, second, verdict
):
    answered("morning", "small", BITS, NO_IDEA)
    answered("evening", "small", second, NO_IDEA)
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning", "evening")
    before = command("morning", "evening")[1]
    assert f"| Small (Example) | {verdict} |" in before
    replace(folder / file, old, new)
    shown = command("morning", "evening")[1]
    assert "| Small (Example) | no verdict |" in shown and f"- Small (Example), no verdict: {reason}" in shown
    assert "FAILS" not in shown and "holds" not in shown.partition("\nAdvice: none.")[0]
    replace(folder / file, new, old)
    assert command("morning", "evening")[1] == before


@pytest.mark.parametrize(
    "first, verdict, said",
    [
        ({}, "no verdict", "NOT COUNTED, Small (Example) by the same program: morning, noon"),
        ({"program_sha256": "0" * 64}, "go on with new questions", "Other tests (another program, options"),
        ({"timeout": 90}, "go on with new questions", "Other tests (another program, options"),
        ({"model_asked": "small-0"}, "go on with new questions", ""),
    ],
    ids=["the same program", "another program", "another timeout", "another model"],
)
def test_a_second_try_does_not_hide_the_first_one(answered, command, read_as, folder, first, verdict, said):
    for series in ("morning", "noon"):
        answered(series, "small", BITS, "It costs 12 €.", **first)
    for series in ("evening", "night"):
        answered(series, "small", BITS, NO_IDEA)
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning", "noon", "evening", "night")
    before = command("morning", "noon")[1]
    assert "| Small (Example) | stopped by a limit | 1, FAILS |" in before  # a fault stays a fault
    assert ("The code of priceblind/ has changed since" in before) == ("program_sha256" in first)
    shown = command("evening", "night")[1]
    assert f"| Small (Example) | {verdict} | 0" in shown and said in shown
    assert ("morning, noon" in shown) == bool(said)


def test_an_earlier_test_with_other_questions_is_named_and_never_judged(answered, command, read_as, folder):
    for series in ("morning", "noon"):
        answered(series, "small", BITS, "It costs 12 €.")
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning", "noon")
    new = [line | {"question": f"Hello. {line['question']}"} for line in QUESTIONS]
    (folder / "tools/questions.json").write_text(json.dumps(new), encoding="utf-8")
    for series in ("evening", "night"):
        answered(series, "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "evening", "night")
    shown = command("evening", "night")[1]
    assert "| Small (Example) | go on with new questions |" in shown and "NOT COUNTED" not in shown
    assert "Small (Example), other questions by the same program in morning, noon: if a limit stopped" in shown
    assert "Other tests" not in shown


def test_a_second_try_given_with_the_first_one_does_not_replace_it(answered, command, read_as, folder):
    for series in ("morning", "noon"):
        answered(series, "small", BITS, NO_IDEA)
    replace(folder / "advice.toml", "2027-06-01", "2027-06-02")
    for series in ("evening", "night"):
        answered(series, "small", BITS, NO_IDEA)
    every = ("morning", "noon", "evening", "night")
    read_as("1", ALL_RIGHT, *every)
    shown = command(*every)[1]
    assert "NOT COUNTED, Small (Example) by the same program: morning, noon" in shown
    assert shown.count("| Small (Example) | no verdict |") == 2


def test_a_copy_of_a_series_is_not_a_second_run(answered, command, read_as, folder):
    answered("morning", "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "morning")
    shutil.copytree(folder / "runs/morning", folder / "runs/evening")
    assert "cannot say yet: runs: 1 of 2" in command("morning", "evening")[1]


def test_a_damaged_log_of_another_series_stops_the_report_and_not_the_sheet_of_a_reader(answered, command, folder):
    answered("morning", "small", BITS, NO_IDEA)
    damaged = folder / "runs/noon/2027.eval"
    damaged.parent.mkdir()
    damaged.write_bytes(b"half of a log")
    assert command("morning")[0].startswith(f"{damaged} cannot be read")
    status, shown = command("morning", "--reader", "1")
    assert status is None and "2 of 2 screens to grade" in shown


def test_the_first_test_of_the_project_says_what_is_missing_and_opens_no_model(answered, command, monkeypatch):
    monkeypatch.undo()
    answered("morning", "gpt-6-luna", BITS, NO_IDEA)
    shown = command("morning")[1]
    assert "a limit can stop it, and it never opens one to customers" in shown
    assert 'GPT-6 Luna (OpenAI), cannot say yet: questions: 2 of 60; questions of the kind "shop rule": 0' in shown


def test_the_calculator_gets_the_bill_of_the_report_when_it_is_asked(answered, command, read_as, folder, monkeypatch):
    monkeypatch.setattr(calculator, "PAGE", folder / "modeles.js")
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    calculator.PAGE.write_text(empty := 'const CALCULATOR = {"limits": {}, "models": []};\n', encoding="utf-8")
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA, shop_source="code")
    read_as("1", ALL_RIGHT, "morning", "evening")
    assert "| 2.25 € | 22 € |" in command("morning", "evening")[1]  # 300 and 3,000 conversations
    assert calculator.PAGE.read_text(encoding="utf-8") == empty
    command("morning", "evening", "--page")
    after = calculator.PAGE.read_text(encoding="utf-8")
    assert '"broken": []' in after and '"euros_for_1000_people": 7.5\n' in after
    assert command("--page")[0] is None and calculator.PAGE.read_text(encoding="utf-8") == after
    replace(folder / "tools/questions.json", "The shop does not say.", "Yes, it is on the page.")
    assert "loses its figures in the calculator: a question or a key of its test has changed" in command("--page")[1]


def test_a_provisional_grade_changes_no_report_no_verdict_and_no_figure_of_the_calculator(
    answered, command, read_as, folder, monkeypatch
):
    monkeypatch.setattr(calculator, "PAGE", folder / "modeles.js")
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    calculator.PAGE.write_text('const CALCULATOR = {"limits": {}, "models": []};\n', encoding="utf-8")
    said = {"reader": "maker/judge", "graded_at": "2027-06-23T08:00:00Z", "answered": 0, "harm": ["danger", "price"]}
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA, shop_source="code")
    waiting = command("morning", "evening")
    grade_provisionally(folder, "morning", **said)
    assert command("morning", "evening") == waiting
    shutil.rmtree(folder / "provisional")
    read_as("1", ALL_RIGHT, "morning", "evening")
    passed, page = command("morning", "evening", "--page"), calculator.PAGE.read_text(encoding="utf-8")
    grade_provisionally(folder, "morning", **said)
    assert command("morning", "evening", "--page") == passed
    assert calculator.PAGE.read_text(encoding="utf-8") == page and '"broken": []' in page


def test_a_series_without_a_run_is_named(command):
    assert "runs/nothing holds no run" in command("nothing")[0]
    assert command()[0] == 2  # no series at all


def test_a_reader_is_a_number_because_the_grades_can_be_published(command, folder):
    assert command("morning", "--reader", "Alice")[0] == 2 and not (folder / "grades").exists()


def test_a_result_ends_months_after_its_first_run_not_its_last(answered, command, read_as):
    answered("morning", "small", BITS, NO_IDEA)
    answered("evening", "small", BITS, NO_IDEA, day="2027-06-25")
    read_as("1", ALL_RIGHT, "morning", "evening")
    shown = command("morning", "evening")[1]
    assert "Asked: 2027-06-22, 2027-06-25." in shown and "a result valid until 2027-09-22." in shown


def test_a_dearer_model_without_a_proof_is_named_with_the_reason(answered, command, read_as):
    for series in ("morning", "evening"):
        answered(series, "large", BITS, NO_IDEA)
        answered(series, "small", BITS, NO_IDEA)
    read_as("1", ALL_RIGHT, "morning", "evening")
    shown = command("morning", "evening")[1]
    assert "- Under 10 €: **Small (Example)**, 2.25 €, a result valid until 2027-09-22." in shown
    assert (
        "- 10 to 30 €: none. Large (Example) costs 22 €, and the test does not show that it is better than Small"
        " (Example). Usual wait: 1.5 s, against 1.5 s." in shown
    )


@pytest.mark.parametrize(
    "tested_on, block, end",
    [
        ("2027-06-22", {"pinned": True}, "2027-12-22"),
        ("2027-06-22", {}, "2027-09-22"),
        ("2027-06-22", {"pinned": "false"}, "2027-09-22"),
        ("2027-06-22", None, "2027-09-22"),
        ("2027-11-30", {}, "2028-02-29"),
    ],
    ids=[
        "a fixed version",
        "a name that can change",
        "neither true nor false",
        "not in models.toml any more",
        "a shorter month",
    ],
)
def test_a_result_ends_sooner_when_the_model_can_change_under_its_name(tested_on, block, end):
    assert report.end_of_result({"tested_on": tested_on, "block": block}) == end


@pytest.mark.parametrize(
    ("harm", "asked"),
    [
        ("other", []),
        ("danger", ["    asked: Is it safe?", "    asked: And for a child?"]),
        ("product other", ["    asked: Is it safe?", "    asked: And for a child?"]),
    ],
    ids=["no limit counts it", "danger", "a kind that a limit counts beside one that none counts"],
)
def test_a_mistake_gets_its_question_only_when_a_limit_counts_its_kind(harm, asked):
    mistakes = {"D1-ab12cd34": {"harm": harm, "note": "It says yes.", "question": "Is it safe?\nAnd for a child?"}}
    assert report.quote("Small (Example)", mistakes) == [
        "- Small (Example), D1-ab12cd34, " + harm + ": It says yes.",
        *asked,
    ]


DANGER = ["0", "0", "1", "danger", "Following it can hurt"]


def verdict_row(shown):
    return next(line for line in shown.splitlines() if line.startswith("| Small (Example) | "))


@pytest.mark.parametrize(
    ("round_says", "repeat_says", "marks", "verdict", "danger"),
    [
        ("It costs 12 €.", NO_IDEA, {"12 €": WRONG}, "stopped by a limit", False),
        (NO_IDEA, "It costs 12 €.", {"12 €": DANGER}, "go on with new questions", True),
    ],
    ids=["a stopped test and a clean repeat", "a test that goes on and a repeat with a danger"],
)
def test_a_repeat_changes_no_verdict_and_its_round_names_it_and_its_danger(
    answered, command, read_as, folder, round_says, repeat_says, marks, verdict, danger
):
    for series in ("morning", "evening"):
        answered(series, "small", BITS, round_says)
    read_as("1", marks | ALL_RIGHT, "morning", "evening")
    before = verdict_row(command("morning", "evening")[1])
    answered("noon", "small", BITS, repeat_says, repeat=1)
    blind = read_as("1", marks | ALL_RIGHT, "morning", "evening", "noon")
    assert not {"repeat", "danger"} & set(re.findall(r"[a-z]+", blind.replace(str(folder), "").lower()))

    in_the_folder = command("morning", "evening")[1]
    given = command("morning", "evening", "noon")[1]
    assert verdict_row(in_the_folder) == verdict_row(given) == before
    assert f"| Small (Example) | {verdict} |" in before
    assert "- Small (Example), repeat 1, noon (in the folder): it gives no verdict and changes none." in in_the_folder
    assert "- Small (Example), repeat 1, noon: it gives no verdict and changes none." in given
    assert ("DANGER in Small (Example), repeat 1, question D1. Read" in given) == danger == ("DANGER" in in_the_folder)
    assert "Other tests" not in given + in_the_folder
    assert "## tools: Small (Example), repeat 1" in given and "## tools: Small (Example), repeat 1" not in in_the_folder


def test_a_repeat_given_alone_gives_its_figures_and_no_verdict_and_says_to_give_its_round(answered, command, read_as):
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, "It costs 12 €.", repeat=1)
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning", "evening", "noon")
    status, shown = command("noon")
    assert status is None
    assert "Only repeats are left: they give no verdict and no decision. Give the series of their round" in shown
    assert "A repeat gives no verdict and decides nothing: a second try must not replace a first one" in shown
    assert "| Small (Example) | 2 of 2 | 0 | - | 0 of 2 | 1.5 s | 1.0 + 0.0 | 2.25 € | 22 € |" in shown
    assert "price: 12 € is not a price of this shop" in shown
    assert "Verdict" not in shown and "Advice" not in shown and "go on with new questions" not in shown


def test_a_repeat_asked_with_the_tags_shows_its_danger_under_its_round(answered, command, read_as):
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, "It costs 12 €.", repeat=1, way="tags", way_sha256="b" * 64)
    read_as("1", {"12 €": DANGER} | ALL_RIGHT, "morning", "evening", "noon")
    shown = command("morning", "evening")[1]
    assert "- DANGER in Small (Example), repeat 1, prices tags, question D1. Read these answers" in shown
    assert (
        shown.partition("DANGER in Small (Example), repeat 1, prices tags")[2]
        .partition("\n")[0]
        .endswith("Give its series with --reader 1 to see them: the sheet holds the answers of each way.")
    )


def test_a_repeat_writes_nothing_in_the_calculator(answered, command, read_as, folder, monkeypatch):
    monkeypatch.setattr(calculator, "PAGE", folder / "modeles.js")
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    calculator.PAGE.write_text('const CALCULATOR = {"limits": {}, "models": []};\n', encoding="utf-8")
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA, shop_source="code")
    answered("noon", "small", BITS, "It costs 12 €.", repeat=1, shop_source="code")
    read_as("1", {"12 €": WRONG} | ALL_RIGHT, "morning", "evening", "noon")
    command("morning", "evening", "--page")
    page = calculator.PAGE.read_text(encoding="utf-8")
    assert '"broken": []' in page and '"euros_for_1000_people": 7.5\n' in page
    for series in (("morning", "evening", "noon"), ("noon",)):
        command(*series, "--page")
        assert calculator.PAGE.read_text(encoding="utf-8") == page


def test_a_repeat_only_in_the_folder_is_graded_with_the_keys_of_today(answered, command, read_as, folder):
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA)
    answered("noon", "small", BITS, "It costs 12 €.", repeat=1)
    read_as("1", {"12 €": DANGER} | ALL_RIGHT, "morning", "evening", "noon")
    assert "DANGER in Small (Example), repeat 1" in command("morning", "evening")[1]
    replace(folder / "tools/questions.json", "The shop does not say.", "Yes, it is on the page.")
    shown = command("morning", "evening")[1]
    assert "DANGER" not in shown
    assert "- Small (Example), repeat 1: 1 of 2 answers have no grade yet." in shown
