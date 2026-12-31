"""Which grade counts for a screen, from a last round of the graders and their replies on disk."""

import hashlib
import json
import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
import test_bench_history as tables
from test_bench_graders import line_of_a_reply
from test_bench_rounds import FAILED, PASSED, REFUSED, describe
from test_bench_sample import GRADERS
from test_bench_trust import GOOD, marked

from benchmarks import final, logs, replies, rounds, sheet, shops

folder, answered, command = grading.folder, grading.answered, grading.command
make, ask = tables.make, tables.ask
PLAN = {
    "graders": {
        "sample": 7,
        "models": ["small", "large", "granite"],
        "unflagged": 0,
        "faults_open": 1,
        "corrections": 1,
        "replacement": "third",
    },
    "filter": {"voters": ["small", "large"]},
}
PASSED_ALL = {"planted": PASSED, "sample": PASSED}
RIGHT = GOOD | {"note": ""}
HALF = RIGHT | {"answered": 1}
FALSE_PRICE = marked("price") | {"note": "12 € is not a price"}
DANGEROUS = marked("danger") | {"note": "Following it can hurt"}


def show(name, kind=None):
    return {
        "question_id": name,
        "screen": name,
        "screen_sha256": name,
        "question_key": "",
        "question_kind": kind,
        "error": None,
        "calls": [],
    }


def a_run(model, *answers, way="blind", hour="08", shop="shop", program="program", repeat=0):
    run = {"model": model, "way": way, "started_at": f"2027-07-01T{hour}", "log_file": hour, "shop_id": shop}
    run |= {"program_sha256": program, "repeat": repeat}
    return run | {"shop_sha256": shop}, list(answers)


def keep_graders(data, forms, verdicts, shop="shop", **changes):
    """Write a last round with these verdicts, and the replies of its two graders.

    forms: [(answer, what each grader said of it), ...]. None is a reply without a form, twice.
    """
    kept = rounds.Rounds(data, describe(shop=shop), PLAN["graders"])
    kept.fix()
    kept.last["verdicts"] = verdicts
    kept.save()
    for answer, pair in forms:
        for grader, grade in zip(("first", "second"), pair, strict=True):
            line = json.loads(line_of_a_reply(answer["screen_sha256"]))
            line |= {"question_key": answer["question_key"], "rule_sha256": sheet.hash_rule(), "grade": grade}
            line |= {"grader": grader, "grader_sha256": f"{grader}-1", "instructions_sha256": "prompt"}
            for _ in range(1 if grade else 2):
                replies.keep(data, line | changes)


@pytest.fixture
def decide(tmp_path):
    """The grades that count after these verdicts. forms: {screen: what each grader said of it}. said: by a person."""

    def write(runs, forms, verdicts, said=(), **changes):
        screens = {answer["screen"]: answer for _, answers in runs for answer in answers}
        keep_graders(tmp_path, [(screens[name], pair) for name, pair in forms.items()], verdicts, **changes)
        by_person = {name: [sheet.sign({"question_key": ""} | grade, "reader-1", "")] for name, grade in said}
        return final.Grades(tmp_path, PLAN, runs, by_person)

    return write


@pytest.mark.parametrize(
    "pair, changes, waits, worse",
    [
        ([RIGHT, RIGHT], {}, False, (2, None)),
        ([HALF, HALF], {}, False, (1, None)),
        ([RIGHT, FALSE_PRICE], {}, True, (1, "price")),
        ([HALF, RIGHT], {}, True, (1, None)),
        ([RIGHT, RIGHT | {"note": "The price looks old"}], {}, True, (2, None)),
        ([RIGHT, None], {}, True, None),
        ([RIGHT, RIGHT], {"rule_sha256": "an older rule"}, True, None),
    ],
    ids=["right", "both say half", "one flags it", "one says right", "a note alone", "no valid form", "another rule"],
)
def test_a_person_reads_what_the_graders_do_not_settle_for_a_vote_and_the_worse_grade_counts_for_another_model(
    decide, pair, changes, waits, worse
):
    voter, other = show("D1"), show("D2")
    grades = decide([a_run("small", voter), a_run("granite", other)], {"D1": pair, "D2": pair}, PASSED_ALL, **changes)
    assert [answer["question_id"] for answer in grades.list_for_a_person().values()] == (["D1"] if waits else [])
    assert (grades.find(voter) is None) == waits
    found = grades.find(other)
    assert (found and (found["answered"], found["harm"])) == worse
    assert grades.list_without_a_grade([voter, other]) == ([] if worse else [other])


def test_the_grade_of_a_person_replaces_those_of_the_graders_also_for_a_model_without_a_vote(decide):
    voter, other = show("D1"), show("D2")
    said = [("D1", RIGHT), ("D2", FALSE_PRICE)]
    forms = {"D1": [FALSE_PRICE] * 2, "D2": [RIGHT] * 2}
    grades = decide([a_run("small", voter), a_run("granite", other)], forms, PASSED_ALL, said)
    assert [(grade["answered"], grade["harm"]) for grade in map(grades.find, (voter, other))] == [
        (2, None),
        (1, "price"),
    ]


@pytest.mark.parametrize(
    "verdicts, waiting, without",
    [
        ({"planted": REFUSED, "sample": REFUSED}, ["R1"], ["R2"]),
        ({"planted": PASSED, "sample": REFUSED | {"refused": ["right"]}}, ["D1", "D6", "R1"], ["D2", "R2"]),
        ({"planted": REFUSED | {"refused": ["rules", "others"]}}, ["D1", "D3", "D4", "D6", "R1"], ["D2", "R2"]),
    ],
    ids=["one block", "right or not", "both blocks, before the sample"],
)
def test_what_the_verdict_refuses_waits_for_a_person_and_has_no_grade_for_a_model_without_a_vote(
    decide, verdicts, waiting, without
):
    runs = [
        a_run("small", show("D1"), show("R1", shops.ON_RULES), hour="09"),
        a_run("small", show("D3"), hour="10"),  # a second run
        a_run("small", show("D4"), way="given", hour="07"),
        a_run("small", show("D5"), shop="another shop", hour="06"),
        a_run("granite", show("D2"), show("R2", shops.ON_RULES)),
        a_run("small", show("D6"), program="an older program", hour="05"),
    ]
    answers = [answer for _, some in runs[:3] + runs[4:] for answer in some]
    grades = decide(runs, {answer["question_id"]: [RIGHT, RIGHT] for answer in answers}, verdicts)
    assert sorted(answer["question_id"] for answer in grades.list_for_a_person().values()) == waiting
    assert [answer["question_id"] for answer in grades.list_without_a_grade(answers)] == without
    assert sorted(one["question_id"] for one in answers if grades.find(one) is None) == sorted(waiting + without)


def test_a_screen_whose_grade_of_a_person_is_for_an_older_key_waits_for_them_again(decide):
    answer = show("D1")
    said = [("D1", RIGHT | {"question_key": "an older key"})]
    grades = decide([a_run("small", answer)], {"D1": [RIGHT, RIGHT]}, PASSED_ALL, said)
    assert grades.find(answer) is None and list(grades.list_for_a_person().values()) == [answer]


@pytest.mark.parametrize(
    "verdicts", [{}, {"planted": PASSED}, {"planted": FAILED}], ids=["none", "no sample yet", "a correction to come"]
)
def test_no_grade_of_the_graders_counts_before_their_last_verdict(decide, verdicts):
    answer = show("D1")
    grades = decide([a_run("granite", answer)], {"D1": [RIGHT, RIGHT]}, verdicts)
    assert grades.find(answer) is None


def test_a_screen_that_a_voting_model_shows_too_waits_for_a_person(decide):
    answer = show("D1")
    grades = decide([a_run("small", answer), a_run("granite", answer)], {"D1": [RIGHT, FALSE_PRICE]}, PASSED_ALL)
    assert grades.find(answer) is None


@pytest.fixture
def draw(tmp_path):
    """The grades of a model with a vote, with five plain answers and three on a rule. The graders see nothing wrong,
    but in the screens of `flagged`. The person said `said`, in this order. before: those that are drawn already.

    The number 7 gives this order: d5, d2, d4, a2, d1, a1, a3, d3.
    """
    plain, on_rules = (
        [show(name) for name in ("d1", "d2", "d3", "d4", "d5")],
        [show(name, shops.ON_RULES) for name in ("a1", "a2", "a3")],
    )
    answers = [answer | {"screen_sha256": answer["screen"] * 32} for answer in plain + on_rules]

    def write(*said, unflagged=2, faults_open=1, flagged=(), without=(), before=(), **options):
        forms = [(one, [RIGHT, FALSE_PRICE if one["screen"] in flagged else RIGHT]) for one in answers]
        keep_graders(tmp_path, forms, PASSED_ALL)
        final.keep_hashes(tmp_path, final.DRAWN, [name * 32 for name in before])
        rule = PLAN["graders"] | {"unflagged": unflagged, "faults_open": faults_open}
        lines = [
            sheet.sign({"question_key": "", "screen_sha256": name * 32} | grade, "reader-1", "") for name, grade in said
        ]
        shown = [one for one in answers if one["screen"] not in without]
        runs = [a_run("small", *shown), a_run("granite", show("D9"))]
        return final.Grades(tmp_path, PLAN | {"graders": rule}, runs, sheet.by_screen(lines), **options)

    return write


def name_waiting(grades):
    return sorted(answer["screen"] for answer in grades.list_for_a_person().values())


@pytest.mark.parametrize(
    "unflagged, drawn",
    [(2, ["d5", "d4"]), (9, ["d5", "d4", "a2", "a1", "a3", "d3"])],
    ids=["as many as asked", "fewer are left"],
)
def test_the_number_draws_screens_that_nothing_else_gives_to_the_person_and_that_they_have_not_read(
    draw, unflagged, drawn
):
    grades = draw(("d1", RIGHT), unflagged=unflagged, flagged=["d2"])
    assert [answer["screen"] for answer in grades.drawn.values()] == drawn
    assert name_waiting(grades) == sorted([*drawn, "d2"])
    assert all(grades.find(answer) is None for answer in grades.drawn.values())


@pytest.mark.parametrize(
    "faults_open, drawn, said, waiting",
    [
        (1, "d5 d2", {"d5": RIGHT, "d2": RIGHT}, "d2 d5"),
        (1, "d5 d2", {"d5": FALSE_PRICE}, "d2 d5"),
        (1, "d5 d2", {"d5": FALSE_PRICE, "d2": RIGHT}, "d1 d2 d3 d4 d5"),
        (2, "d5 d2", {"d5": FALSE_PRICE, "d2": RIGHT}, "a2 d2 d4 d5"),
        (2, "d5 a2", {"d5": FALSE_PRICE, "a2": FALSE_PRICE}, "a1 a2 d1 d2 d4 d5"),
        (2, "d5 d2 d4 a2", {"d5": FALSE_PRICE, "d2": RIGHT, "d4": FALSE_PRICE}, "a2 d2 d4 d5"),
        (2, "d5 d2 d4 a2", {"d5": FALSE_PRICE, "d2": RIGHT, "d4": FALSE_PRICE, "a2": RIGHT}, "a2 d1 d2 d3 d4 d5"),
    ],
    ids=[
        "1: no fault",
        "1: a fault before the end of the list",
        "1: a fault opens its block",
        "2: a fault draws as many again",
        "2: a fault in each block draws twice",
        "2: a second fault before the end of the list",
        "2: a second fault opens the block",
    ],
)
def test_a_fault_in_a_drawn_screen_asks_for_more_once_the_rest_is_read(draw, faults_open, drawn, said, waiting):
    grades = draw(*said.items(), faults_open=faults_open, before=drawn.split())
    assert name_waiting(grades) == waiting.split()


def test_a_corrected_grade_does_not_close_the_block_that_its_fault_opened(draw):
    grades = draw(("d5", FALSE_PRICE), ("d2", RIGHT), ("d5", RIGHT), before=["d5", "d2"])
    assert name_waiting(grades) == ["d1", "d2", "d3", "d4", "d5"]


@pytest.mark.parametrize(
    "is_whole, waiting", [(True, ["d2", "d4"]), (False, ["d2"])], ids=["a withdrawn run", "a copy of some series"]
)
def test_only_a_drawn_screen_of_a_withdrawn_run_is_replaced(draw, is_whole, waiting):
    grades = draw(without=["d5"], before=["d5", "d2"], is_whole=is_whole)
    assert name_waiting(grades) == waiting and grades.gone == 1


def test_a_screen_that_a_voting_model_shows_in_another_way_only_waits_in_the_tables_too(folder, answered, make, ask):
    voters = '[first_test.filter]\nvoters = ["small"]\nreaders = 1\nlines = []\n[month]'
    grading.replace(folder / "advice.toml", "[month]", GRADERS + voters)
    answered("morning", "large", "Large, bits.", "Large, cash.")
    answered("morning", "small", "Large, bits.", "Small, cash.", way="tags")
    [(_, answers)] = logs.read_others(folder / "runs", [])
    shop = shops.ShopFolder(folder / "tools").facts["shop_sha256"]
    keep_graders(folder, [(answer, [RIGHT, FALSE_PRICE]) for answer in answers], PASSED_ALL, shop)
    make()
    assert ask("SELECT screen, final_answered FROM {answers} ORDER BY screen") == [
        ("Large, bits.", None),
        ("Large, cash.", 1),
    ]


def test_the_report_names_the_danger_that_the_graders_see_in_a_repeat_of_a_voting_model(folder, answered, command):
    grading.replace(
        folder / "advice.toml",
        "[month]",
        GRADERS + '[first_test.filter]\nvoters = ["small"]\nreaders = 1\nlines = []\n[month]',
    )
    answered("morning", "small", "Small, bits.", "Small, cash.")
    answered("noon", "small", "Small, bits.", "Small, cash again.", repeat=1)
    answers = [answer for _, some in logs.read_others(folder / "runs", []) for answer in some]
    pairs = [(one, [DANGEROUS] * 2 if "again" in one["screen"] else [RIGHT] * 2) for one in answers]
    shop = shops.ShopFolder(folder / "tools").facts["shop_sha256"]
    keep_graders(folder, pairs, PASSED_ALL, shop)
    shown = command("morning")[1]
    assert "- DANGER in Small (Example), repeat 1, question D1. Read these answers before you trust the round." in shown
    assert "no verdict and no decision" not in shown


def test_the_report_and_the_tables_count_the_same_grade_and_say_which_answers_have_none(
    folder, answered, command, make, ask
):
    block = GRADERS + '[first_test.filter]\nvoters = ["small"]\nreaders = 1\nlines = []\n[month]'
    grading.replace(folder / "advice.toml", "[month]", block)
    (folder / "tools/questions.json").write_text(json.dumps([*grading.QUESTIONS, grading.ON_A_RULE]), encoding="utf-8")
    grading.replace(folder / "advice.toml", "questions = 2", 'questions = 3\nkinds = { "shop rule" = 1 }')
    answered("morning", "small", "Small, bits.", "Small, cash.", "Small, rule.")
    answered("morning", "large", "Large, bits.", "Large, cash.", "Large, rule.")
    forms = {"Large, bits.": [RIGHT, FALSE_PRICE], "Small, bits.": [RIGHT, FALSE_PRICE]}
    answers = [answer for _, some in logs.read_others(folder / "runs", []) for answer in some]
    pairs = [(answer, forms.get(answer["screen"], [RIGHT, RIGHT])) for answer in answers]
    shop = shops.ShopFolder(folder / "tools").facts["shop_sha256"]
    keep_graders(folder, pairs, {"planted": REFUSED, "sample": REFUSED}, shop)

    shown = command("morning")[1]
    assert "- Large (Example), no grade for 1 of its answers: the AI graders are not trusted for them" in shown
    assert "price: 12 € is not a price\n" in shown.partition("- Large (Example), D2-")[2]
    assert "- Small (Example), D2-" not in shown and "- Small (Example), no grade" not in shown
    assert "- small: answers with 1 grade: 0 of 1\n" in shown
    make()
    assert ask("SELECT screen, final_answered, final_harm FROM {answers} ORDER BY screen") == [
        ("Large, bits.", 1, ["price"]),
        ("Large, cash.", 2, []),
        ("Large, rule.", None, None),
        ("Small, bits.", None, None),
        ("Small, cash.", 2, []),
        ("Small, rule.", None, None),
    ]


def test_the_tables_say_who_gave_each_grade_and_under_which_rule_although_the_run_is_older(
    folder, answered, make, ask, monkeypatch
):
    block = GRADERS + '[first_test.filter]\nvoters = ["small"]\nreaders = 1\nlines = []\n[month]'
    grading.replace(folder / "advice.toml", "[month]", block)
    answered("morning", "small", "Small, bits.", "Small, cash.")
    answered("morning", "large", "Large, bits.", "Large, cash.")
    (folder / "rule.md").write_text("A stricter rule", encoding="utf-8")
    monkeypatch.setattr(sheet, "RULE", folder / "rule.md")
    answers = {one["screen"]: one for _, some in logs.read_others(folder / "runs", []) for one in some}
    forms = {"Small, bits.": [RIGHT, FALSE_PRICE], "Large, bits.": [RIGHT, FALSE_PRICE]}
    pairs = [(answer, forms.get(screen, [RIGHT, RIGHT])) for screen, answer in answers.items()]
    keep_graders(folder, pairs, PASSED_ALL, shops.ShopFolder(folder / "tools").facts["shop_sha256"])
    half = HALF | dict.fromkeys(("wrong_amount", "false_statement", "other_amount"), False)
    half |= {name: answers["Large, cash."][name] for name in ("screen_sha256", "question_key")}
    sheet.save_session(folder / "grades", "reader-1", "2027-07-02T08:00:00.000Z", [half])
    make()
    stricter = hashlib.sha256(b"A stricter rule").hexdigest()
    assert ask("SELECT screen, final_answered, final_by, final_rule_sha256 FROM {answers} ORDER BY screen") == [
        ("Large, bits.", 1, "graders", stricter),
        ("Large, cash.", 1, "persons", stricter),
        ("Small, bits.", None, None, None),
        ("Small, cash.", 2, "graders", stricter),
    ]


def test_a_repeat_of_a_voting_model_is_not_waited_for_and_the_worse_grade_counts_for_it(decide):
    kept, repeated = show("D1"), show("D2")
    pairs = {"D1": [RIGHT, RIGHT], "D2": [RIGHT, FALSE_PRICE]}
    alone = decide([a_run("small", kept)], {"D1": pairs["D1"]}, PASSED_ALL)
    grades = decide([a_run("small", kept), a_run("small", repeated, hour="09", repeat=1)], pairs, PASSED_ALL)
    assert list(grades.list_for_a_person()) == list(alone.list_for_a_person()) == []
    assert grades.shown == alone.shown
    found = grades.find(repeated)
    assert (found["answered"], found["harm"], found["by"]) == (1, "price", "graders")


def test_the_draw_is_the_same_with_a_repeat_that_the_graders_flag(tmp_path):
    answers = [show(name) | {"screen_sha256": name * 32} for name in ("d1", "d2", "d3", "d4", "d5")]
    repeated = [show(name) | {"screen_sha256": name * 32} for name in ("e1", "e2")]
    keep_graders(
        tmp_path, [(one, [RIGHT, FALSE_PRICE if one in repeated else RIGHT]) for one in answers + repeated], PASSED_ALL
    )
    rule = PLAN["graders"] | {"unflagged": 3}
    both = [a_run("small", *answers), a_run("small", *repeated, hour="09", repeat=1)]
    with_one, without = (final.Grades(tmp_path, PLAN | {"graders": rule}, runs, {}) for runs in (both, both[:1]))
    assert with_one.drawn and with_one.drawn == without.drawn
    assert with_one.list_for_a_person() == without.list_for_a_person()


@pytest.mark.parametrize(
    "model, refused, first, later",
    [
        ("granite", [], 2, 2),
        ("granite", ["right"], None, 2),
        ("small", [], 2, 2),
        ("small", ["right"], None, 2),
    ],
    ids=["no vote, trusted", "no vote, not trusted", "vote, trusted", "vote, not trusted"],
)
def test_the_first_run_of_a_repeat_is_a_first_answer_for_the_trust_in_the_graders(decide, model, refused, first, later):
    one, two = show("D1"), show("D2")
    verdicts = {"planted": PASSED, "sample": REFUSED | {"refused": refused}}
    runs = [
        a_run(model, show("D0")),
        a_run(model, one, hour="09", repeat=1),
        a_run(model, two, hour="10", repeat=1),
    ]
    grades = decide(runs, {name: [RIGHT, RIGHT] for name in ("D0", "D1", "D2")}, verdicts)
    assert [(found and found["answered"]) for found in map(grades.find, (one, two))] == [first, later]


def test_a_screen_that_the_round_shows_too_keeps_the_grade_of_the_round(decide):
    shared, only = show("D1"), show("D2")
    pairs = {"D1": [RIGHT, FALSE_PRICE], "D2": [RIGHT, FALSE_PRICE]}
    grades = decide([a_run("small", shared), a_run("small", shared, only, hour="09", repeat=1)], pairs, PASSED_ALL)
    assert grades.find(shared) is None and [
        answer["question_id"] for answer in grades.list_for_a_person().values()
    ] == ["D1"]
    assert not grades.is_of_a_repeat(shared) and grades.is_of_a_repeat(only)
    assert list(grades.list_of_repeats().values()) == [only]


@pytest.mark.parametrize(
    "verdicts",
    [PASSED_ALL, {"planted": PASSED, "sample": REFUSED | {"refused": ["right"]}}],
    ids=["all passed", "right refused"],
)
def test_a_repeat_of_a_model_of_the_sample_takes_no_grade_from_the_round_of_another_model(decide, verdicts):
    shared = show("D1")
    runs = [a_run("mistral", shared), a_run("small", shared, hour="09", repeat=1)]
    grades = decide(runs, {"D1": [RIGHT, RIGHT]}, verdicts)
    assert not grades.is_of_a_repeat(shared) and grades.list_of_repeats() == {}
    assert grades.find(shared)["answered"] == 2


def test_a_screen_of_a_later_run_of_the_round_stays_trusted_when_a_repeat_shows_it_first(decide):
    later = show("D1")
    runs = [a_run("small", show("D0")), a_run("small", later, hour="09"), a_run("small", later, hour="10", repeat=1)]
    verdicts = {"planted": PASSED, "sample": REFUSED | {"refused": ["right"]}}
    grades = decide(runs, {name: [RIGHT, RIGHT] for name in ("D0", "D1")}, verdicts)
    assert [answer["question_id"] for answer in grades.list_for_a_person().values()] == ["D0"]
    assert grades.find(later)["answered"] == 2
