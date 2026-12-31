import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmarks import basis, calculator, models, sheet, shops
from benchmarks.stop import Stop

BLOCK = {
    "label": "Small (Example)",
    "url": "https://api.example.com/v1",
    "name": "small-1",
    "options": {"max_tokens": 600},
    "read": 1.0,
    "written": 4.0,
}
NEW = {"label": "New (Example)", "name": "new-1"}
TITLE = {"title": "A price that is false"}
SETTINGS = {"prices_read": "2027-06-22", "dollars_for_a_euro": 1.25, "models": {"small": BLOCK, "new": BLOCK | NEW}}
ASKED = {
    "name": "small-1",
    "host": "api.example.com",
    "api": "openai",
    "options": {"max_tokens": 600},
    "timeout": None,
}
PLAN = {
    "title": "A test",
    "decided": date(2027, 1, 1),
    "questions": 60,
    "kinds": {"shop rule": 24},
    "runs": 3,
    "stops": {
        "promise": {"title": "False price", "harms": ["price"], "at_most": 1},
        "wait": {"title": "Wait", "over_seconds": 10, "without": ["shop rule"], "at_most": 5},
    },
}
LIMITS = {
    "decided": "2027-01-01",
    "questions": 60,
    "kinds": {"shop rule": 24},
    "runs": 3,
    "stops": {
        "promise": {"harms": ["price"], "at_most": 1, "of": 60},
        "wait": {"over_seconds": 10, "without": ["shop rule"], "at_most": 5, "of": 108},
    },
}
MONTH = {"questions": 3, "read_more": 1.25, "conversations": [300]}
LINE = {"question": "Can I pay in cash?", "key": "The shop does not say."}
GARDEN = SimpleNamespace(id="garden_shop", questions=[LINE])
ANSWERS = [{"question": LINE["question"], "question_key": LINE["key"]}] * 3


def rest_on(*runs, program="p1"):
    return basis.describe_basis([{"run_id": name, "program_sha256": program} for name in runs], ANSWERS)


OLD = {
    "date": "2027-01-05",
    "broken": [],
    "read": 1600,
    "written": 125,
    "rests_on": rest_on("a", "b", "c"),
    "euros_for_1000_people": 6.0,
}
FIGURES = {"read": 1599.6, "written": 124.7}
SEEN = {"promise": {"seen": 3, "holds": False}, "wait": {"seen": 4, "holds": True}}
VERDICT = {"stops": SEEN, "missing": [], "refused": [], "passed": False}
PASSED = VERDICT | {"stops": SEEN | {"promise": {"seen": 1, "holds": True}}, "passed": True}
RUN = {
    "model": "small",
    "shop_source": "code",
    "shop_id": "garden_shop",
    "host": "api.example.com",
    "model_asked": "small-1",
    "api": "openai",
    "model_options": {"max_tokens": 600},
    "timeout": None,
}
TESTED = {
    "runs": [RUN] * 3,
    "marks": [],
    "figures": FIGURES,
    "verdict": VERDICT,
    "block": BLOCK,
    "tested_on": "2027-06-20",
    "rests_on": rest_on("d", "e", "f"),
}


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setattr(calculator, "PAGE", tmp_path / "modeles.js")
    publish(OLD)
    return calculator.PAGE


def publish(tried):
    page = {"limits": LIMITS, "models": [{"label": BLOCK["label"], "asked": ASKED, "tried": tried}]}
    calculator.PAGE.write_text(f"const CALCULATOR = {json.dumps(page)};\n", encoding="utf-8")


def read(page):
    return json.loads(page.read_text(encoding="utf-8").partition("const CALCULATOR = ")[2].rstrip(";\n"))


def test_the_calculator_gets_the_verdict_and_the_bill_of_the_last_test(page):
    older = TESTED | {"tested_on": "2027-01-05", "verdict": PASSED}
    calculator.write(SETTINGS, PLAN, MONTH, GARDEN, [TESTED, older])
    small = {"label": "Small (Example)", "asked": ASKED, "read": 1.0, "written": 4.0}
    tried = {
        "date": "2027-06-20",
        "broken": ["promise"],
        "seen": {"promise": 3, "wait": 4},
        "read": 1600,
        "written": 125,
        "rests_on": rest_on("d", "e", "f"),
        "euros_for_1000_people": 6.0,  # 3,000 questions of 2,000 tokens read at $1 and 125 written at $4
    }
    assert read(page) == {
        "prices_read": "2027-06-22",
        "dollars_for_a_euro": 1.25,
        "questions_for_a_person": 3,
        "limits": LIMITS,
        "models": [
            small | {"tried": tried},
            small | {"label": "New (Example)", "asked": ASKED | {"name": "new-1"}, "tried": None},
        ],
    }


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"runs": [RUN | {"shop_source": "private"}]}, "this is another shop"),
        ({"runs": [RUN | {"shop_id": "book_shop"}]}, "this is another shop"),
        ({"verdict": VERDICT | {"refused": ["the limits changed"], "passed": None}}, "no verdict, the limits changed"),
        ({"marks": ["files changed since the commit"]}, "a run is marked, files changed since the commit"),
        ({"verdict": VERDICT | {"missing": ["questions: 36 of 60"]}}, "not the whole test, questions: 36 of 60"),
        ({"rests_on": rest_on("d") | {"questions": "0123abcd"}}, "a question or a key of its test has changed"),
        ({"figures": None, "verdict": None}, "no answer came yet"),
        ({"figures": FIGURES | {"read": None}}, "never answered"),
        ({"runs": [RUN | {"model_options": {"max_tokens": 900}}]}, "another address, name of model, api, options"),
        ({"runs": [RUN | {"timeout": 90}]}, "options or timeout"),
        ({"runs": [RUN | {"model": "removed"}]}, "removed is not in the calculator"),
        ({"block": BLOCK | {"read": 0}}, "no public price"),
    ],
    ids=[
        "private",
        "another public shop",
        "a refused verdict",
        "marked",
        "stopped by a limit before the end",
        "the keys of a copy of the shop",
        "no answer yet",
        "failed each time",
        "other options now",
        "another timeout now",
        "not in models.toml",
        "own machine",
    ],
)
def test_figures_that_cannot_be_published_leave_the_old_ones(page, capsys, change, reason):
    calculator.write(SETTINGS, PLAN, MONTH, GARDEN, [TESTED | change])
    assert read(page)["models"][0]["tried"] == OLD
    assert reason in capsys.readouterr().out


@pytest.mark.parametrize(
    "block, plan, tried",
    [
        ({"written": 8.0}, {}, OLD | {"euros_for_1000_people": 7.2}),
        ({"label": "Small 1 (Example)"}, {}, OLD),
        ({"name": "small-2"}, {}, None),
        ({"options": {"max_tokens": 600, "reasoning_effort": "low"}}, {}, None),
        ({"timeout": 90}, {}, None),
        ({}, {"stops": PLAN["stops"] | {"promise": PLAN["stops"]["promise"] | {"at_most": 0}}}, None),
        ({}, {"title": "The same test", "stops": PLAN["stops"] | {"promise": PLAN["stops"]["promise"] | TITLE}}, OLD),
    ],
    ids=[
        "a new price",
        "a new label",
        "another model",
        "other options",
        "another timeout",
        "another limit",
        "another title",
    ],
)
def test_the_old_figures_follow_the_settings_or_leave(page, capsys, block, plan, tried):
    settings = SETTINGS | {"models": {"small": BLOCK | block}}
    calculator.write(settings, PLAN | plan, MONTH, GARDEN, [])
    assert read(page)["models"][0]["tried"] == tried
    assert ("Small (Example) loses its figures in the calculator: " in capsys.readouterr().out) == (tried is None)
    calculator.write(SETTINGS, PLAN, MONTH, GARDEN, [])
    assert read(page)["models"][0]["tried"] == (tried and OLD)


@pytest.mark.parametrize(
    "rule, questions, reason",
    [
        ("Another rule.", [LINE], "an older grading_rule.md"),
        (None, [LINE | {"key": "Yes, in the shop."}], "a question or a key of its test has changed"),
        (None, [LINE | {"question": "Do you take cash?"}], "a question or a key of its test has changed"),
        (None, [{"question": "A new one?", "key": "Yes."}, LINE], ""),
    ],
    ids=["another rule", "another key", "another question", "one question more"],
)
def test_the_old_figures_leave_when_their_grades_are_for_another_text(
    page, capsys, tmp_path, monkeypatch, rule, questions, reason
):
    if rule:
        (tmp_path / "rule.md").write_text(rule, encoding="utf-8")
        monkeypatch.setattr(sheet, "RULE", tmp_path / "rule.md")
    calculator.write(SETTINGS, PLAN, MONTH, SimpleNamespace(id="garden_shop", questions=questions), [])
    assert read(page)["models"][0]["tried"] == (None if reason else OLD)
    assert reason in capsys.readouterr().out


@pytest.mark.parametrize(
    "broken, runs, program, verdict, shown",
    [
        (["promise"], "def", "p1", PASSED, "old"),
        (["promise"], "abcd", "p1", PASSED, "new"),
        (["promise"], "def", "p2", PASSED, "new"),
        ([], "def", "p1", VERDICT, "new"),
        ([], "abc", "p1", PASSED | {"refused": ["asked again since"], "passed": None}, "none"),
        (["promise"], "abc", "p1", VERDICT | {"refused": ["asked again since"], "passed": None}, "old"),
    ],
    ids=[
        "a second try after a stop by a limit",
        "the same runs, graded again",
        "a second try with another program",
        "a stop by a limit after a good result",
        "the same runs give no verdict any more",
        "the runs of a stop by a limit give no verdict any more",
    ],
)
def test_the_good_runs_alone_do_not_replace_a_stop_by_a_limit(page, broken, runs, program, verdict, shown):
    publish(old := OLD | {"broken": broken})
    new = TESTED | {"verdict": verdict, "rests_on": rest_on(*runs, program=program)}
    calculator.write(SETTINGS, PLAN, MONTH, GARDEN, [new])
    tried = read(page)["models"][0]["tried"]
    assert tried == {"old": old, "none": None}.get(shown, tried)
    assert (tried or {}).get("date") == {"old": "2027-01-05", "new": "2027-06-20"}.get(shown)


def test_the_published_page_follows_the_files_of_the_settings(page):
    """If it fails: uv run --group bench python -m benchmarks.grade --page"""
    repository = Path(__file__).resolve().parents[1]
    published = (repository / "docs/modeles.js").read_text(encoding="utf-8")
    page.write_text(published, encoding="utf-8")
    calculator.write(models.load(), *basis.load_plan(), shops.ShopFolder(shops.GARDEN), [])
    assert page.read_text(encoding="utf-8") == published


@pytest.mark.parametrize("text", ["", "const CALCULATOR = {;"], ids=["empty", "cut"])
def test_a_page_that_cannot_be_read_is_named_and_kept(page, text):
    page.write_text(text, encoding="utf-8")
    with pytest.raises(Stop, match=r"modeles.js cannot be used"):
        calculator.write(SETTINGS, PLAN, MONTH, GARDEN, [TESTED])
    assert page.read_text(encoding="utf-8") == text
