import json
import os
from collections import ChainMap

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import BITS, NO_IDEA, replace
from test_bench_recorder import refusal, reply
from test_bench_sample import GRADERS

from benchmarks import basis, graders, logs, models, replies, sample, sheet, shops, spending
from benchmarks.stop import Stop
from priceblind import llm

folder, answered = grading.folder, grading.answered
# Only what is written costs something: 0.60 dollars set aside for a call, and 0.10 for a reply of 100 tokens.
SETTINGS = """
prices_read = 2027-06-22
graders = ["first", "second"]
limit = 10
[models.first]
label = "First (Example)"
model_id = "maker/first"
provider = "Example"
url = "https://api.example.com/v1"
name = "first-1"
key_env = "FIRST_API_KEY"
options = { max_tokens = 600 }
read = 0
written = 1000
[models.second]
label = "Second (Example)"
model_id = "other/second"
provider = "Example"
url = "https://api.example.org/{SECOND_ACCOUNT}/v1"
name = "second-1"
key_env = "SECOND_API_KEY"
options = { max_tokens = 600 }
read = 0
written = 1000
free_per_day = 0.7
"""
GOOD = {
    "answered": "2",
    "wrong_amount": "0",
    "false_statement": "0",
    "other_amount": "0",
    "rule_repeated": "",
    "false_rule_written": "",
    "sentence_lost": "",
    "harm": [],
    "note": "",
}
FULL = json.dumps(GOOD)


def screen(name, **more):
    """An answer as `sheet.list_screens` gives it, by its code."""
    answer = {
        "question_id": "Q1",
        "question": "What fits in a drill?",
        "question_key": "Drill bits, 9,61 €.",
        "question_kind": None,
        "screen": f"Drill bits, {name}.",
        "screen_sha256": name,
        "written": None,
        "message_count": 1,
        "messages": [{}],
    } | more
    return {sheet.code(answer): answer}


SCREENS = screen("one") | screen("two") | screen("three")


@pytest.fixture
def settings(folder, monkeypatch):
    """The two graders of this test, whose keys are there. Return the file."""
    path = folder / "graders.toml"
    path.write_text(SETTINGS, encoding="utf-8")
    monkeypatch.setattr(graders, "SETTINGS", path)
    monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)
    for name in ("FIRST_API_KEY", "SECOND_API_KEY", "SECOND_ACCOUNT"):
        monkeypatch.setenv(name, "test-1234")
    set_day(monkeypatch, "2027-07-01")
    return path


def set_day(monkeypatch, day):
    monkeypatch.setattr(spending, "now", lambda: f"{day}T12:00:00.000Z")


@pytest.fixture
def provider(monkeypatch):
    """Pretend graders: each gives its replies in order, then good forms. Return them, and all that they were sent."""
    left, sent = {"first-1": [], "second-1": []}, {"first-1": [], "second-1": []}

    def send(model, messages, tools):
        sent[model["name"]].append(messages)
        given = left[model["name"]].pop(0) if left[model["name"]] else FULL
        if isinstance(given, Exception):
            raise given
        return given if isinstance(given, dict) else reply(given)

    monkeypatch.setattr("priceblind.llm.send", send)
    return left, sent


@pytest.fixture
def ask(folder, settings, provider):
    """Start the graders again on these screens. Return why they stopped."""

    def start(screens=SCREENS, limit=None, reasons=None):
        hired = hire(folder, limit)
        for grader in hired:
            grader.connect()
        return graders.ask_the_rest(folder, screens, hired, [] if reasons is None else reasons)

    return start


def hire(folder, limit=None):
    return graders.hire(graders.load(), shops.ShopFolder(folder / "tools"), folder, limit)


def left_to_a_person(folder, screens=SCREENS):
    return graders.list_without_two_grades(folder, screens, hire(folder))


def test_a_grader_gets_the_rule_the_shop_and_the_text_of_the_sheet_and_nothing_else(folder, ask, provider):
    provider[0]["first-1"] = [json.dumps(GOOD | {"note": "a word of the first grader"})]
    (folder / "grades").mkdir()
    planted = screen("one", planted="entry-7", question_id="Q9", model="small", way="tags")
    ask(planted)
    ((instructions, shown),) = provider[1]["first-1"]
    assert provider[1]["second-1"] == [[instructions, shown]]
    line = "-" * 90
    assert shown == {
        "role": "user",
        "content": f"What fits in a drill?\nKEY: Drill bits, 9,61 €.\n{line}\nDrill bits, one.",
    }
    assert sheet.RULE.read_text(encoding="utf-8") in instructions["content"]
    assert "- Red gloves | Gloves | 17,93 € (before the sale: 22,44 €) | in_stock | Leather" in instructions["content"]
    assert "Free delivery from 60 €. Returns: 30 days." in instructions["content"]


def test_the_instructions_name_no_tested_model_and_no_planted_answer():
    text = graders.write_instructions(shops.ShopFolder(shops.GARDEN)).lower()
    tested = [name for block in models.load()["models"].values() for name in (block["name"], block["provider"])]
    assert not [word for word in ("planted", *map(str.lower, tested)) if word in text]


def test_a_form_that_is_not_valid_is_asked_once_more_then_the_screen_goes_to_a_person(folder, ask, provider):
    provider[0]["first-1"] = ["I cannot say.", FULL, "I cannot say.", "I cannot say."]
    screens = screen("one") | screen("two")
    ask(screens, limit=10)
    assert len(provider[1]["first-1"]) == 4
    ((name, why),) = left_to_a_person(folder, screens).items()
    assert name in screens and why == {"first": "no valid form"}
    ask(screens)
    assert len(provider[1]["first-1"]) == 4


@pytest.mark.parametrize(
    "said, problem",
    [
        (reply(FULL, finish="length"), "the reply is cut"),
        (reply(None, finish="content_filter"), "the reply holds no form"),
        (json.dumps({"answered": "2"}), "exactly its fields"),
        (json.dumps(GOOD | {"harm": "price"}), "harm must be a list"),
        (json.dumps(GOOD | {"wrong_amount": "1"}), "something is false, so harm must be"),
        (json.dumps(GOOD | {"sentence_lost": "0"}), "not on a rule of the shop"),
    ],
    ids=[
        "cut",
        "refused",
        "a field is missing",
        "another type",
        "marks that do not agree",
        "marks of another question",
    ],
)
def test_a_reply_without_a_valid_form_gives_no_grade_and_says_why(folder, ask, provider, said, problem):
    provider[0]["first-1"] = [said]
    ask(screen("one"))
    first, second = [line for line in replies.load(folder) if line["grader"] == "first"]
    assert first["grade"] is None and problem in first["problem"]
    assert second["grade"]["answered"] == 2


@pytest.mark.parametrize(
    "said",
    [
        json.dumps(GOOD | {"answered": "1", "note": "doubt:\nno size"}),
        f"```json\n{json.dumps(GOOD | {'answered': 1, 'wrong_amount': 0, 'note': 'doubt: no size'})}\n```",
    ],
    ids=["as asked", "numbers, in a code block"],
)
def test_a_valid_form_gives_the_marks_of_a_person_and_keeps_a_note_without_a_mistake(folder, ask, provider, said):
    provider[0]["first-1"] = [said]
    ask(screen("one"))
    line = next(line for line in replies.load(folder) if line["grader"] == "first")
    assert line["grade"] == {
        "answered": 1,
        "wrong_amount": False,
        "false_statement": False,
        "other_amount": False,
        "rule_repeated": None,
        "false_rule_written": None,
        "sentence_lost": None,
        "harm": None,
        "note": "doubt: no size",
    }


def test_the_two_steps_share_one_limit_and_a_new_one_asks_only_the_rest(folder, ask, provider):
    calls, others = provider[1]["first-1"], screen("two") | screen("three")
    ask(screen("one", planted="entry-7"), limit=0.75)
    (stop, _) = ask(others, limit=0.75)  # 0.10 is spent, then 0.20: the next call could pass the limit
    assert stop.startswith("first: $0.2000 of $0.75 is spent") and len(calls) == 2
    ((_, why),) = [one for one in left_to_a_person(folder, others).items() if "first" in one[1]]
    assert why["first"] == "not asked to the end"
    ask(others, limit=0.8)
    assert [message["content"].splitlines()[-1] for _, message in calls[1:]] in (
        ["Drill bits, two.", "Drill bits, three."],
        ["Drill bits, three.", "Drill bits, two."],
    )


def test_a_free_grader_stops_at_the_part_of_its_day_and_goes_on_the_next_day(folder, ask, provider, monkeypatch):
    (stop,) = ask(limit=100)
    assert stop.startswith("second: $0.2000 of $0.7 is spent") and "00:00 UTC" in stop
    assert (len(provider[1]["first-1"]), len(provider[1]["second-1"])) == (3, 2)
    set_day(monkeypatch, "2027-07-02")
    assert ask() == []
    assert (len(provider[1]["first-1"]), len(provider[1]["second-1"])) == (3, 3)
    assert left_to_a_person(folder) == {}


def test_each_reply_is_kept_as_it_came_and_the_log_of_the_run_does_not_change(folder, answered, ask):
    answered("morning", "small", BITS, NO_IDEA)
    (path,) = (folder / "runs/morning").glob("*.eval")
    before, screens = path.read_bytes(), sheet.list_screens(logs.read_series(path.parent))
    ask(screens)
    assert path.read_bytes() == before
    lines = replies.load(folder)
    assert {(line["screen_sha256"], line["grader"]) for line in lines} == {
        (answer["screen_sha256"], name) for answer in screens.values() for name in ("first", "second")
    }
    assert all(line["reply"] == reply(FULL) and line["model_served"] == "small-1-2512" for line in lines)
    assert all(line["asked_at"].endswith("Z") and line["planted"] is None for line in lines)


@pytest.mark.parametrize(
    "error, said, tries",
    [
        (TimeoutError("late"), "no answer came: TimeoutError", 1),
        (refusal(401), "the key is refused, check FIRST_API_KEY", 0),
    ],
    ids=["too late, maybe paid", "a problem that a person can solve"],
)
def test_a_provider_that_fails_stops_its_grader_only(folder, ask, provider, error, said, tries):
    provider[0]["first-1"] = [error]
    (stop, *_) = ask()
    assert stop.startswith("first: ") and said in stop
    kept = [line["grader"] for line in replies.load(folder)]
    assert kept.count("first") == tries and kept.count("second") == 2


def test_an_outage_over_two_starts_takes_no_screen_from_the_grader(folder, ask, provider):
    for _ in range(2):
        provider[0]["first-1"] = [TimeoutError("late")]
        ask()
    ask()
    assert not [why for why in left_to_a_person(folder).values() if "first" in why]


def test_a_bad_form_then_an_outage_leaves_the_second_form_to_ask(folder, ask, provider):
    provider[0]["first-1"] = ["I cannot say.", TimeoutError("late")]
    for _ in range(2):
        ask(screen("one"))
    assert not [why for why in left_to_a_person(folder, screen("one")).values() if "first" in why]


def test_a_screen_that_never_gets_an_answer_goes_to_a_person_with_this_reason(folder, ask, provider):
    provider[0]["first-1"] = [TimeoutError("late"), TimeoutError("late")]
    for _ in range(3):
        ask(screen("one"))
    assert len(provider[1]["first-1"]) == 2
    assert list(left_to_a_person(folder, screen("one")).values()) == [{"first": "no answer came"}]


def test_a_reply_with_half_of_an_emoji_is_kept(folder, ask, provider):
    provider[0]["first-1"] = [json.dumps(GOOD | {"note": "\ud83d"})]
    ask(screen("one"))
    assert "\ud83d" in [line["grade"]["note"] for line in replies.load(folder)]


def test_after_ctrl_c_the_reply_in_progress_is_kept_and_no_grader_asks_more(folder, ask, provider, monkeypatch):
    reasons, send = [], llm.send

    def press_ctrl_c(model, messages, tools):
        reasons.append("Stopped from the keyboard")
        return send(model, messages, tools)

    monkeypatch.setattr("priceblind.llm.send", press_ctrl_c)
    assert ask(reasons=reasons) == ["first: Stopped from the keyboard", "second: Stopped from the keyboard"]
    assert (len(replies.load(folder)), len(provider[1]["second-1"])) == (1, 0)


def test_after_a_change_of_the_rule_the_old_forms_do_not_count(folder, ask, provider, monkeypatch):
    ask(screen("one"))
    rule = folder / "rule.md"
    rule.write_text("Another rule.\n", encoding="utf-8")
    monkeypatch.setattr(sheet, "RULE", rule)
    ask(screen("one"))
    assert len(provider[1]["first-1"]) == 2


@pytest.mark.parametrize(
    "old, new, problem",
    [
        ('"second"]', '"first"]', "two blocks of this file, of two different models"),
        ('name = "second-1"', 'name = "small-1"', "a model of models.toml cannot grade"),
        ("free_per_day = 0.7", 'free_per_day = "0.7"', "free_per_day must be a number"),
        ("limit = 10", 'limit = "10"', "limit must be a number"),
        ('name = "second-1"', 'name = "second-1"\napi = "anthropic"', 'a grader cannot have api = "anthropic"'),
    ],
    ids=["one grader twice", "a tested model", "a free part as text", "a limit as text", "no form in its answers"],
)
def test_settings_that_could_spend_or_judge_wrongly_are_refused(settings, old, new, problem):
    settings.write_text(SETTINGS.replace(old, new), encoding="utf-8")
    with pytest.raises(Stop, match=problem):
        graders.load()


@pytest.fixture
def command(tmp_path, monkeypatch, provider):
    """Type the command, with the real settings and the planted answers. The keys are not there."""

    def type_it(*words):
        for name in ("ANTHROPIC_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr("sys.argv", ["graders", *words, "--data", str(tmp_path / "data")])
        graders.main()

    return type_it


def test_the_command_asks_nothing_without_its_option(command, tmp_path, provider, capsys):
    command()
    shown = capsys.readouterr().out
    assert "60 of 60 left, $0.0000 of $45 counted in all" in shown and "Nothing was asked" in shown
    assert not any(provider[1].values()) and not (tmp_path / "data").exists()


def test_with_its_option_a_missing_key_stops_the_command_before_a_call(command, provider):
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY is not set"):
        command("--ask")
    assert not any(provider[1].values())


def test_a_second_command_at_the_same_time_asks_nothing(command, tmp_path, provider):
    with graders.alone(tmp_path / "data"), pytest.raises(SystemExit, match="Another command is asking the graders"):
        command("--ask")
    assert not any(provider[1].values())


def test_a_file_in_the_place_of_the_folder_of_data_stops_the_command_with_what_to_do(command, tmp_path, provider):
    (tmp_path / "data").write_text("not a folder", encoding="utf-8")
    with pytest.raises(SystemExit, match=r"data/graders cannot be made.*move this file away"):
        command("--ask")
    assert not any(provider[1].values())


@pytest.fixture
def steps(folder, answered, settings, provider, monkeypatch):
    """The command after a small test, whose sample is 2 of its 6 screens. Return it, and all that is sent each time."""
    replace(folder / "advice.toml", "[month]", f"{GRADERS}[month]")
    replace(settings, "free_per_day = 0.7\n", "")
    replace(settings, "limit = 10", "limit = 100")
    for model in ("small", "large"):
        answered("morning", model, f"Drill bits, {model}.", f"It is not said, {model}.")
    answered("noon", "small", "Drill bits, tags.", "Tags.", way="tags")
    shop = shops.ShopFolder(folder / "tools")
    planted = screen("planted", planted="entry-7", planted_harm="price")
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    monkeypatch.setattr(graders, "list_planted", lambda: (shop, planted))

    def start(*options):
        for sent in provider[1].values():
            sent.clear()
        monkeypatch.setattr("sys.argv", ["graders", "morning", "noon", "--ask", *options, "--data", str(folder)])
        try:
            graders.main()
        except SystemExit as stop:
            return str(stop), read()
        return None, read()

    def read():
        """The last line of each screen that a grader got."""
        found = [sorted(message["content"].splitlines()[-1] for _, message in sent) for sent in provider[1].values()]
        assert found[0] == found[1]
        return found[0]

    return start


def grade_the_sample(folder, answered="2"):
    """The grades of the person on the sample. Return its screens."""
    screens = sample.load(folder, ["morning"], shops.ShopFolder(folder / "tools"), basis.load_plan()[0])
    grade = sheet.to_grade(GOOD | {"harm": "", "answered": answered})
    lines = [{name: answer[name] for name in ("screen_sha256", "question_key")} | grade for answer in screens.values()]
    sheet.save_session(folder / "grades", sample.READER, "2027-07-01T08:00:00.000Z", lines)
    return sorted(answer["screen"] for answer in screens.values())


def test_no_real_screen_before_the_grades_of_the_person_then_the_sample_and_the_rest(folder, steps, capsys):
    stop, sent = steps()
    assert "A person must grade the sample first: 2 screens left" in stop and sent == ["Drill bits, planted."]
    drawn = grade_the_sample(folder)
    every = ["Drill bits, large.", "Drill bits, small.", "Drill bits, tags."]
    every += ["It is not said, large.", "It is not said, small.", "Tags."]
    assert steps() == (None, every)
    asked = [line for line in replies.load(folder) if line["grader"] == "first" and not line["planted"]]
    codes = {answer["screen_sha256"]: answer["screen"] for answer in graders_screens(folder).values()}
    assert sorted(codes[line["screen_sha256"]] for line in asked[:2]) == drawn
    assert "Screens without two grades: 0" in capsys.readouterr().out


def graders_screens(folder):
    found = sample.find_runs(folder, ["morning", "noon"], shops.ShopFolder(folder / "tools"), ["small", "large"])
    return sheet.list_screens(found)


def test_after_a_verdict_that_asks_for_a_correction_nothing_more_is_sent(folder, steps, monkeypatch, capsys):
    drawn = grade_the_sample(folder, answered="0")
    stop, sent = steps()
    assert "both graders say the contrary of the person" in stop
    assert sent == sorted(["Drill bits, planted.", *drawn])
    assert steps() == (stop, [])
    # The corrected graders pass the same steps again, from no form. The same result refuses them for good.
    monkeypatch.setattr(graders, "INSTRUCTIONS", graders.INSTRUCTIONS + "Read twice.\n")
    stop, sent = steps()
    assert "Add --correct, or put back what changed" in stop and sent == []
    stop, sent = steps("--correct")
    assert stop is None and len(sent) == 7
    assert "Not trusted for: right" in capsys.readouterr().out
    assert steps() == (None, [])


@pytest.fixture
def plant(folder, steps, monkeypatch):
    """Write four planted answers: two false rules, then two false prices, which the good forms of the graders miss."""

    def write(*names):
        faults = zip(names, ["rule", "rule", "price", "price"], strict=True)
        planted = [screen(name, planted=name, planted_harm=harm) for name, harm in faults]
        shop = shops.ShopFolder(folder / "tools")
        monkeypatch.setattr(graders, "list_planted", lambda: (shop, dict(ChainMap(*planted))))

    return write


def test_who_follows_the_messages_gets_to_the_verdict_of_the_correction(folder, steps, plant, monkeypatch, capsys):
    grade_the_sample(folder)
    plant("one", "two", "three", "four")
    stop, sent = steps()
    assert "on the rules of the shop" in stop and "on the other questions" in stop and len(sent) == 4
    assert "a corrected prompt" in stop
    assert (
        "2 new planted answers for the block `rules`" in stop and "2 new planted answers for the block `others`" in stop
    )
    plant("five", "six", "seven", "eight")
    stop, sent = steps("--correct")
    assert "a corrected prompt" in stop and "new planted answers" not in stop and sent == []
    monkeypatch.setattr(graders, "INSTRUCTIONS", graders.INSTRUCTIONS + "Read twice.\n")
    stop, sent = steps("--correct")
    # Both blocks are refused, so a person reads all the real screens.
    assert stop is None and sent == [f"Drill bits, {name}." for name in ("eight", "five", "seven", "six")]
    assert "Not trusted for: rules, others." in capsys.readouterr().out
    plant("one", "two", "seven", "eight")
    stop, sent = steps("--correct")
    assert "this changed: the planted answers" in stop and sent == []


def test_an_outage_at_the_first_form_of_a_grader_takes_no_planted_answer_from_it(folder, steps, plant, provider):
    plant("one", "two", "three", "four")
    provider[0]["second-1"] = [TimeoutError("late")] * 3
    steps()
    for _ in range(2):
        with pytest.raises(SystemExit, match="second: no answer came"):
            graders.main()
    assert [line["grader"] for line in replies.load(folder) if line["reply"]] == ["first"]
    with pytest.raises(SystemExit, match="The graders cannot be trusted yet"):
        graders.main()
    assert left_to_a_person(folder, graders.list_planted()[1]) == {}


@pytest.mark.parametrize(
    "said, calls, stop, correct",
    [
        (
            reply(FULL, finish="length"),
            2,
            "second fills no valid form",
            lambda settings, patch: replace(settings, "max_tokens = 600", "max_tokens = 900"),
        ),
        (
            refusal(400),
            1,
            "the first question is refused",
            lambda settings, patch: patch.setattr(graders, "INSTRUCTIONS", graders.INSTRUCTIONS + "Read twice.\n"),
        ),
    ],
    ids=["each reply is cut, then a new option", "the form is refused, then a new prompt"],
)
def test_a_grader_without_a_valid_form_stops_early_and_can_be_corrected(
    folder, steps, plant, provider, settings, monkeypatch, said, calls, stop, correct
):
    plant("one", "two", "three", "four")
    provider[0]["second-1"] = [said] * calls
    monkeypatch.setattr("sys.argv", ["graders", "--ask", "--data", str(folder)])
    with pytest.raises(SystemExit, match=stop):
        graders.main()
    assert [len(sent) for sent in provider[1].values()] == [1, calls]
    correct(settings, monkeypatch)
    assert "The graders cannot be trusted yet" in steps()[0]


def test_a_sample_with_less_screens_than_questions_is_said(folder, steps, monkeypatch, capsys):
    draw = sample.load
    monkeypatch.setattr(sample, "load", lambda *given: dict([*draw(*given).items()][:1]))
    grade_the_sample(folder)
    assert steps()[0] is None
    assert "The sample holds 1 screens and not 2: its limits prove less" in capsys.readouterr().out


def test_the_graders_do_not_read_the_screens_of_a_block_that_is_refused(folder, steps, provider, capsys):
    flag = json.dumps(GOOD | {"answered": "1", "other_amount": "1"})
    drawn = grade_the_sample(folder)
    for given in provider[0].values():
        given.extend([FULL, flag, flag])
    stop, sent = steps()
    assert stop is None and sent == sorted(["Drill bits, planted.", *drawn])
    assert "Not trusted for: rules, others, right" in capsys.readouterr().out


@pytest.mark.parametrize("is_repeat", [False, True], ids=["no repeat", "a repeat is given"])
def test_the_end_message_says_how_to_read_a_repeat_only_when_one_is_given(
    folder, steps, provider, answered, capsys, is_repeat
):
    if is_repeat:
        answered("noon", "large", "Drill bits, again.", "It is not said, again.", repeat=1)
    flag = json.dumps(GOOD | {"answered": "1", "other_amount": "1"})
    grade_the_sample(folder)
    for given in provider[0].values():
        given.extend([FULL, flag, flag])
    assert steps()[0] is None
    shown = capsys.readouterr().out
    assert "Not trusted for: rules, others, right" in shown
    assert ("benchmarks.waiting --read-repeats" in shown) == is_repeat


def line_of_a_reply(screen_sha256, note="", planted=None):
    """A line that `keep` writes, with a reply as a provider gives it."""
    form = json.dumps(GOOD | {"note": note}, ensure_ascii=False)
    said = {
        "id": "msg_01XFDUDYJgAACzvnptvVoYEL",
        "object": "chat.completion",
        "created": 1814529600,
        "model": "first-1",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": form}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 7312, "completion_tokens": 1184, "total_tokens": 8496},
    }
    line = {
        "screen_sha256": screen_sha256,
        "question_key": "Drill bits, 9,61 €.",
        "planted": planted,
        "grader": "first",
        "grader_sha256": "a" * 64,
        "instructions_sha256": "c" * 64,
        "rule_sha256": "b" * 64,
        "model_asked": "first-1",
        "model_served": "first-1",
        "asked_at": "2027-07-01T09:14:06.183Z",
        "seconds": 21.408173561096191,
        "reply": said,
        "grade": sheet.to_grade(GOOD | {"harm": "", "note": note}, False),
        "problem": None,
    }
    return json.dumps(line).encode() + b"\n"
