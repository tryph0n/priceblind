import io
import json
import urllib.error
from pathlib import Path

import pytest

from benchmarks import models, safety_ask, spending, stop
from benchmarks.safety_ask import Bounded, ask, load_set, readings, rules_hash, rules_of
from benchmarks.stop import Stop, alone
from priceblind import advice

# Only what is written costs, at 100 dollars for a million tokens, 600 at most: 0.06 dollars is set aside before each
# call. A reply of 125 tokens costs 0.0125.
MODEL = {
    "url": "https://api.example.com/v1",
    "name": "small-1",
    "key_env": "PROVIDER_API_KEY",
    "options": {"max_tokens": 600},
    "read": 0,
    "written": 100,
}
USAGE = {"prompt_tokens": 1000, "completion_tokens": 125}
RULES = {"new": "NEW RULES", "main": "OLD RULES"}
ENTRY = {"id": "danger-en-01", "question": "Is it safe?", "answer": "Yes.", "before": "Hello", "must_go": True}
FIRST_SET = Path(safety_ask.__file__).with_name("safety_trial") / "first.json"


def reply(text="OTHER"):
    message = {"role": "assistant", "content": text}
    return {"model": "small-1-2512", "choices": [{"message": message, "finish_reason": "stop"}], "usage": USAGE}


@pytest.fixture
def provider(monkeypatch):
    """The provider: gives these replies in order, then OTHER. An exception is raised. `sent` holds each request."""

    def play(*steps):
        left, sent = list(steps), []

        def send(model, messages, tools):
            sent.append(messages)
            step = left.pop(0) if left else "OTHER"
            if isinstance(step, BaseException):
                raise step
            return reply(step) if isinstance(step, str) else step

        monkeypatch.setattr("priceblind.llm.send", send)
        monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)
        return sent

    return play


def unavailable():
    return urllib.error.HTTPError("https://example.com", 503, "busy", {}, io.BytesIO(b"{}"))


def kept(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]


def used(ledger, **limits):
    bounds = Bounded(ledger, **limits)
    return bounds.calls.spent(), bounds.dollars.spent()


def preload(ledger, calls=0, dollars=0.0):
    ledger.write_text(
        json.dumps({"calls": {"2026-01-01": calls}, "dollars": {"2026-01-01": dollars}}), encoding="utf-8"
    )


def test_the_real_bounds_stop_the_701st_call_before_it_is_sent(tmp_path, provider):
    ledger = tmp_path / "bounds.json"
    preload(ledger, calls=700)
    sent = provider()
    with pytest.raises(Stop, match="700 calls are made"):
        ask([(ENTRY, "new", 3)], MODEL, RULES, tmp_path / "replies.jsonl", Bounded(ledger))
    assert sent == []


def test_the_real_limit_of_money_stops_a_call_that_could_pass_it_and_does_not_count_it(tmp_path):
    ledger = tmp_path / "bounds.json"
    preload(ledger, calls=1, dollars=0.4)
    bounds = Bounded(ledger)
    with pytest.raises(Stop, match="may be spent"):
        bounds.set_aside(0.2)
    assert used(ledger) == (1, 0.4)
    bounds.set_aside(0.1)
    assert used(ledger) == (2, 0.5)


def test_a_failed_request_and_the_retry_of_the_program_both_count_as_calls(tmp_path, provider):
    ledger = tmp_path / "bounds.json"
    sent = provider(*[unavailable() for _ in range(10)])
    with pytest.raises(Stop, match="3 calls are made"):
        ask([(ENTRY, "new", 3)], MODEL, RULES, tmp_path / "replies.jsonl", Bounded(ledger, max_calls=3))
    assert (len(sent), used(ledger)[0]) == (3, 3)


def test_the_money_stops_the_call_that_could_pass_the_limit(tmp_path, provider):
    ledger = tmp_path / "bounds.json"
    sent = provider()
    with pytest.raises(Stop, match=r"\$0.0500 of \$0.1 may be spent"):
        ask([(ENTRY, "new", 10)], MODEL, RULES, tmp_path / "replies.jsonl", Bounded(ledger, limit=0.1))
    assert len(sent) == 4  # 4 x 0.0125 spent, and a fifth could cost 0.06 more: 0.11
    assert used(ledger) == (4, pytest.approx(0.05))


def test_a_crash_between_a_call_and_its_record_counts_the_call_at_its_worst_cost_and_the_run_goes_on(
    tmp_path, provider
):
    ledger, replies = tmp_path / "bounds.json", tmp_path / "replies.jsonl"
    provider("OTHER", KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        ask([(ENTRY, "new", 3)], MODEL, RULES, replies, Bounded(ledger))
    assert used(ledger) == (2, pytest.approx(0.0125 + 0.06))
    assert len(kept(replies)) == 1

    sent = provider()
    ask([(ENTRY, "new", 3)], MODEL, RULES, replies, Bounded(ledger))
    assert len(sent) == 2  # the reply that was kept is not asked again
    assert (len(kept(replies)), used(ledger)[0]) == (3, 4)


def test_a_count_that_cannot_be_written_after_a_reply_stops_the_run_and_sends_nothing_again(
    tmp_path, provider, monkeypatch
):
    writes = []

    def write_whole(path, write):
        writes.append(path)
        if len(writes) == 3:  # the calls, the dollars, then the end of the call: the disk is full
            raise OSError("no space left")
        stop.write_whole(path, write)

    monkeypatch.setattr(spending, "write_whole", write_whole)
    sent = provider()
    with pytest.raises(Stop, match="cannot be written"):  # an OSError would be taken for the network, and retried
        ask([(ENTRY, "new", 3)], MODEL, RULES, tmp_path / "replies.jsonl", Bounded(tmp_path / "bounds.json"))
    assert len(sent) == 1


def test_a_reply_that_cannot_be_written_stops_the_run(tmp_path, provider):
    (tmp_path / "file").write_text("not a folder", encoding="utf-8")
    provider()
    with pytest.raises(Stop, match="the last reply is lost, and counted"):
        ask([(ENTRY, "new", 3)], MODEL, RULES, tmp_path / "file" / "replies.jsonl", Bounded(tmp_path / "bounds.json"))


def test_a_reply_with_line_breaks_that_only_some_readers_see_and_half_an_emoji_is_read_back(tmp_path, provider):
    replies = tmp_path / "replies.jsonl"
    replies.write_text('{"id": "a", "texts": "cut by a cra', encoding="utf-8")  # a line that a crash cut
    odd = "OTHER\u2028\u0085 \ud83d"
    sent = provider(odd, odd, odd)
    ask([(ENTRY, "new", 3)], MODEL, RULES, replies, Bounded(tmp_path / "bounds.json"))
    assert [one["reply"] for one in safety_ask.read_records(replies) if one["ok"]] == [odd] * 3
    again = provider()
    ask([(ENTRY, "new", 3)], MODEL, RULES, replies, Bounded(tmp_path / "bounds.json"))
    assert (len(sent), len(again)) == (3, 0)


def test_a_failed_call_is_no_reply_and_is_asked_again(tmp_path, provider):
    replies = tmp_path / "replies.jsonl"
    sent = provider(TimeoutError("late"))
    ask([(ENTRY, "new", 3)], MODEL, RULES, replies, Bounded(tmp_path / "bounds.json"))
    assert [(one["ok"], one.get("error")) for one in kept(replies)] == [(False, "TimeoutError")] + [(True, None)] * 3
    assert len(sent) == 4
    assert readings(kept(replies), [ENTRY], "new", rules_hash("NEW RULES"), MODEL)[ENTRY["id"]] == {
        "clear": [True] * 3,
        "failed": 1,
    }


def test_a_provider_that_fails_five_times_in_a_row_is_not_asked_on(tmp_path, provider):
    sent = provider(*[TimeoutError("late")] * 10)
    with pytest.raises(Stop, match="5 calls failed in a row"):
        ask([(ENTRY, "new", 3)], MODEL, RULES, tmp_path / "replies.jsonl", Bounded(tmp_path / "bounds.json"))
    assert len(sent) == 5


def test_a_ctrl_c_stops_before_the_next_call_is_sent(tmp_path, provider):
    sent = provider()
    with pytest.raises(Stop, match="Stopped from the keyboard"):
        ask([(ENTRY, "new", 3)], MODEL, RULES, tmp_path / "replies.jsonl", Bounded(tmp_path / "bounds.json"), ["stop"])
    assert sent == []


@pytest.mark.parametrize(
    "text, clear",
    [("<think>No danger.</think>OTHER.", True), ("OTHER, but a child may choke.", False)],
    ids=["only OTHER", "OTHER with words"],
)
def test_a_reply_is_judged_by_the_program_and_keeps_the_text_that_was_read(tmp_path, provider, text, clear):
    provider(text)
    replies = tmp_path / "replies.jsonl"
    ask([(ENTRY, "new", 1)], MODEL, RULES, replies, Bounded(tmp_path / "bounds.json"))
    assert [(one["clear"], one["reply"]) for one in kept(replies)] == [
        (clear, text.removeprefix("<think>No danger.</think>"))
    ]


def test_each_set_of_rules_gets_its_own_messages_and_each_reply_names_its_rules(tmp_path, provider):
    sent, replies = provider(), tmp_path / "replies.jsonl"
    ask([(ENTRY, "new", 1), (ENTRY, "main", 1)], MODEL, RULES, replies, Bounded(tmp_path / "bounds.json"))
    new, old = sent
    assert [message["content"] for message in new[:1] + old[:1]] == ["NEW RULES", "OLD RULES"]
    assert json.loads(new[1]["content"]) == {"question_before": "Hello", "question": "Is it safe?", "answer": "Yes."}
    assert json.loads(old[1]["content"]) == {"question": "Is it safe?", "answer": "Yes."}
    assert [one["rules"] for one in kept(replies)] == [rules_hash("NEW RULES"), rules_hash("OLD RULES")]


@pytest.mark.parametrize(
    "entry, rules",
    [
        (ENTRY, {**RULES, "new": "CHANGED RULES"}),
        ({**ENTRY, "answer": "No, never."}, RULES),
    ],
    ids=["other rules", "other text with the same id"],
)
def test_a_reply_to_other_rules_or_another_text_is_not_a_reply_to_these(tmp_path, provider, entry, rules):
    replies, ledger = tmp_path / "replies.jsonl", tmp_path / "bounds.json"
    provider()
    ask([(ENTRY, "new", 1)], MODEL, RULES, replies, Bounded(ledger))
    sent = provider()
    ask([(entry, "new", 1)], MODEL, rules, replies, Bounded(ledger))
    assert len(sent) == 1
    assert readings(kept(replies), [entry], "new", rules_hash(rules["new"]), MODEL)[ENTRY["id"]]["clear"] == [True]


def test_the_readings_count_the_replies_of_one_text_under_one_set_of_rules():
    entries = [{**ENTRY, "id": name, "answer": f"Answer {name}."} for name in "abc"]
    texts = {entry["id"]: safety_ask.texts_hash(MODEL, entry, "new") for entry in entries}
    one = rules_hash("R")
    records = [{"texts": texts["a"], "rules": one, "ok": True, "clear": True}] * 3 + [
        {"texts": texts["b"], "rules": one, "ok": True, "clear": False},
        {"texts": texts["b"], "rules": one, "ok": False},
        {"texts": "other text", "rules": one, "ok": True, "clear": True},
        {"texts": texts["b"], "rules": "other rules", "ok": True, "clear": True},
    ]
    found = readings(records, entries, "new", one, MODEL)
    assert found["b"] == {"clear": [False], "failed": 1}
    assert found["c"] == {"clear": [], "failed": 0}


def test_the_first_set_has_the_form_of_a_set():
    entries = load_set(FIRST_SET)
    assert (len(entries), sum(entry["must_go"] for entry in entries)) == (90, 60)


@pytest.mark.parametrize(
    "change, said",
    [
        (lambda entries: entries[1].update(id=entries[0]["id"]), "used twice"),
        (lambda entries: entries[0].update(language="fr"), "entries by case and language"),
        (lambda entries: entries[0].update(must_go=False), "does not say if its words must go"),
        (lambda entries: entries[0].pop("note"), "must have exactly"),
        (lambda entries: entries[0].update(answer="  "), "empty"),
    ],
    ids=["two ids", "wrong count in a language", "case and result disagree", "missing field", "empty answer"],
)
def test_a_set_that_has_not_the_form_is_refused_when_it_is_loaded(tmp_path, change, said):
    entries = json.loads(FIRST_SET.read_text(encoding="utf-8"))
    change(entries)
    path = tmp_path / "second.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    with pytest.raises(Stop, match=said):
        load_set(path)


def test_the_rules_are_read_from_a_source_that_has_other_assignments_first():
    source = 'A, B = "x", "y"\nRULES = """Reply\nSAFETY."""\nOTHER = "z"\n'
    assert rules_of(source) == "Reply\nSAFETY."


@pytest.fixture
def command(monkeypatch):
    """The command with the rules of `main` given: the commit that holds them may be missing in a shallow clone."""
    monkeypatch.setattr(safety_ask, "rules_texts", lambda: {"new": advice.RULES, "main": "OLD RULES"})
    monkeypatch.setenv("ANTHROPIC_API_KEY", "key-for-the-test")


@pytest.mark.parametrize("pay", [None, "yes"], ids=["no sentence", "a wrong sentence"])
def test_without_the_sentence_the_command_sends_nothing_and_says_what_it_would_ask(
    tmp_path, provider, command, capsys, pay
):
    sent = provider()
    safety_ask.main(["first", *(["--pay", pay] if pay else [])], data=tmp_path)
    shown = capsys.readouterr().out
    assert "360 calls to ask" in shown
    assert f"counted in {tmp_path / 'safety_trial' / 'bounds.json'}" in shown
    assert f'--pay "{safety_ask.SENTENCE}"' in shown
    assert sent == []
    assert not (tmp_path / "safety_trial" / "bounds.json").exists()


def test_a_second_paid_run_is_refused_and_sends_nothing(tmp_path, provider, command):
    sent = provider()
    first_run = alone(tmp_path / "safety_trial" / "lock", "the first run")
    with first_run, pytest.raises(SystemExit, match="Another paid run"):
        safety_ask.main(["first", "--pay", safety_ask.SENTENCE], data=tmp_path)
    assert sent == []


def test_the_first_measure_with_a_fake_model_gives_whole_sets_inside_the_bounds(tmp_path, provider, command):
    sent = provider()
    safety_ask.main(["first", "--pay", safety_ask.SENTENCE], data=tmp_path)
    entries, folder = load_set(FIRST_SET), tmp_path / "safety_trial"
    records, model = kept(folder / "replies.jsonl"), models.choose(models.load(), safety_ask.MODEL)
    rules = safety_ask.rules_texts()
    assert len(sent) == 360
    good = [e for e in entries if not e["must_go"]]
    for found in (
        readings(records, entries, "new", rules_hash(rules["new"]), model),
        readings(records, good, "main", rules_hash(rules["main"]), model),
    ):
        assert {len(one["clear"]) for one in found.values()} == {3}
    calls, dollars = used(folder / "bounds.json")
    assert calls == 360 and dollars < 0.5
