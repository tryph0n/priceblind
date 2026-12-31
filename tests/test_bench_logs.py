import io
import os
import re
import threading
import zipfile
from pathlib import Path

import pytest
from test_bench_recorder import MODEL, SEARCH, play, refusal, reply

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from inspect_ai import eval_set
from inspect_ai.log import read_eval_log, write_eval_log

from benchmarks import backup, logs, models, private
from benchmarks.recorder import Budget, Recorder
from benchmarks.shops import hash_file
from benchmarks.stop import Stop
from priceblind import advice

QUESTIONS = [
    {"id": "D2", "question": "How do I drill a wall?", "key": "The drills.", "kind": "need", "amounts": ["64,83"]},
    {"id": "D1", "question": "Can I pay in cash?", "key": "The shop does not say.", "facts": {"verdict": "unknown"}},
]
CASH = ("Can I pay in cash?",)
THREE = ("Is the corded drill light?", "What does it cost?", "Can I return it?")
# The conversation is not the last one: what comes after it must stay in its place.
WITH_A_CONVERSATION = [QUESTIONS[0], {"id": "T1", "messages": [*THREE], "key": "Yes, 64,83 €."}, QUESTIONS[1]]
FACTS = {
    "model": "small",
    "shop_id": "tools",
    "shop_sha256": "5" * 64,
    "stops": [],
    "way": "blind",
    **models.prices(MODEL),
}


def take_turns(ask, order):
    """The same function, called from one thread for each question: each waits for the end of those before it."""
    ended = {texts: threading.Event() for texts in order}

    def wait(*texts):
        for earlier in order[: order.index(texts)]:
            assert ended[earlier].wait(timeout=30)
        try:
            return ask(*texts)
        finally:
            ended[texts].set()

    return wait


@pytest.fixture
def ask_all(shop, tmp_path, monkeypatch):
    """Run the questions with a provider that gives these replies. Return what was asked, the run, its answers.

    order: the texts of all the questions that are left, to have Inspect ask them in this order. Else, it chooses.
    """

    def run(*replies, questions=QUESTIONS, order=()):
        asked = []
        monkeypatch.setattr("priceblind.llm.send", play(replies))
        monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)
        shop.model = MODEL
        recorder = Recorder(shop, Budget(100))

        def ask(*texts):
            asked.append(texts)
            return recorder.ask(*texts)

        if order:  # all of them start, and each one waits for its turn
            together = {"max_samples": len(order)}
            monkeypatch.setattr(logs, "eval_set", lambda tasks, **given: eval_set(tasks, **given | together))
        logs.ask_all(tmp_path / "2027-06", FACTS, questions, take_turns(ask, order) if order else ask)
        ((found, answers),) = logs.read_series(tmp_path / "2027-06")
        return asked, found, answers

    return run


def test_a_log_gives_the_rows_of_the_record_of_all_the_tests(ask_all):
    usage = {"prompt_tokens": 1000, "completion_tokens": 100, "prompt_tokens_details": {"cached_tokens": 600}}
    _, found, answers = ask_all(
        refusal(503), reply(SEARCH, usage), reply("See [P2]. It costs 12 €."), reply("No.", finish="length")
    )
    assert (found["series"], found["finished"], found["model"], found["stops"]) == ("2027-06", True, "small", [])
    assert found["started_at"] < found["finished_at"] and found["log_file"].startswith("2027-06/")
    first, last = answers
    assert (first["question_id"], first["question_kind"], first["question_facts"]) == (
        "D2",
        "need",
        {"amounts": ["64,83"]},
    )
    assert (last["question_id"], last["question_kind"], last["question_facts"]) == ("D1", None, {"verdict": "unknown"})
    (message,) = first["messages"]
    assert message["cards"] == [{"product_id": "A2", "title": "Corded drill", "price": "64,83\u00a0€", "why": "cited"}]
    assert message["sentences"][-1] == {"sentence": "It costs 12 €.", "removed": "amount of money"}
    assert [(call["status"], call["model_served"], call["stop_reason"]) for call in first["calls"]] == [
        (503, None, None),
        (200, "small-1-2512", "stop"),
        (200, "small-1-2512", "stop"),
        (200, "small-1-2512", "stop"),
    ]
    assert [(call["is_safety_check"], call["stop_reason"]) for call in last["calls"]] == [
        (False, "length"),
        (True, "stop"),
    ]
    assert (first["searches"], first["input_tokens"], first["output_tokens"]) == (1, 2300, 202)
    assert (first["cache_read_tokens"], first["cache_write_tokens"]) == (600, None)
    assert first["cost_usd"] == pytest.approx(0.202)  # 202 tokens written, at 1,000 dollars for a million


def test_the_warnings_that_a_log_keeps_are_no_numbers_of_a_person(ask_all, tmp_path):
    ask_all(refusal(500), refusal(500), reply(("no_such_tool", {})), reply("No.", finish="length"))
    (path,) = (tmp_path / "2027-06").glob("*.eval")
    text = "\n".join(backup.read_archive(path.read_bytes()).values())
    assert text.count('"event":"logger"') == 3  # an error 500, a tool that failed, a cut answer
    assert private.search(text, {}) == set()


def test_a_public_log_has_one_fixed_date_in_place_of_the_local_hour_of_each_member(ask_all, tmp_path):
    ask_all(reply("Yes."), reply("No."))
    (path,) = (tmp_path / "2027-06").glob("*.eval")
    content = logs.without_machine(path.read_bytes())
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        members = len(archive.namelist())
    # An archive has each date twice, and zipfile reads the one of the central directory only.
    dates = re.findall(rb"PK\x03\x04.{6}(.{4})|PK\x01\x02.{8}(.{4})", content, re.DOTALL)
    assert members > 2 and sorted(dates) == [(b"", b"\0\0\x21\0")] * members + [(b"\0\0\x21\0", b"")] * members


def test_a_conversation_of_three_messages_is_one_row_with_what_was_said_at_each_message(ask_all):
    asked, found, (_, row, _) = ask_all(
        *map(reply, ("Yes.", "It is light.", SEARCH, "See [P2]. It costs 12 €.", "I do not know.", "No.")),
        questions=WITH_A_CONVERSATION,
    )
    assert asked[1] == THREE and (found["questions"], found["finished"]) == (3, True)
    assert (row["question_id"], row["attempt"], row["error"]) == ("T1", 1, None)
    assert row["question"] == "Is the corded drill light?\nWhat does it cost?\nCan I return it?"
    assert [message["question"] for message in row["messages"]] == [*THREE]
    assert [[(one["sentence"], one["removed"]) for one in message["sentences"]] for message in row["messages"]] == [
        [("It is light.", None)],
        [("See [P2].", None), ("It costs 12 €.", "amount of money")],
        [("I do not know.", None)],
    ]
    assert all(message["screen"] in row["screen"] for message in row["messages"])
    assert "It costs 12 €." not in row["screen"]
    assert [(call["message"], call["is_safety_check"]) for call in row["calls"]] == [
        *((1, False), (1, True)),
        *((2, False), (2, False), (2, True)),
        *((3, False), (3, True)),
    ]
    assert (row["searches"], row["cost_usd"]) == (1, pytest.approx(0.406))  # four replies, three safety checks


def test_a_conversation_that_the_provider_did_not_answer_is_asked_again_and_keeps_its_first_try(ask_all):
    _, before, (first, lost, last) = ask_all(
        *(reply("Yes."), reply("It is light."), TimeoutError(), reply("No.")), questions=WITH_A_CONVERSATION
    )
    assert (lost["attempt"], lost["error"]) == (1, "TimeoutError") and "It is light." in lost["screen"]
    assert [message["error"] for message in lost["messages"]] == [None, "TimeoutError"]

    asked, found, answers = ask_all(*map(reply, ("One.", "Two.", "Three.")), questions=WITH_A_CONVERSATION)
    assert ask_all(questions=WITH_A_CONVERSATION) == ([], found, answers)  # nothing is left, and the file is the same
    again = answers.pop(2)
    assert asked == [THREE] and answers == [first, lost, last]
    assert (again["question_id"], again["attempt"], again["error"]) == ("T1", 2, None)
    assert again["cost_usd"] == pytest.approx(0.306)  # its own three replies and their checks, not the first try
    assert (found["run_id"], found["questions"], found["finished"]) == (before["run_id"], 3, True)


@pytest.mark.parametrize("order", [(THREE, CASH), (CASH, THREE)], ids=["the conversation first", "it last"])
def test_a_stop_in_a_conversation_leaves_no_try_and_the_other_answers_stay(ask_all, order):
    """After a stop, Inspect can ask what is left in one order or the other."""
    with pytest.raises(Stop, match=r"the key is refused.*in no answer: \$0\.1020"):
        ask_all(reply("Yes."), reply("One."), refusal(401), questions=WITH_A_CONVERSATION)
    # No reply can be a rule of the shop: the filter would remove it, and no safety check would be paid.
    replies = map(reply, ("One.", "Two.", "Three.", "Four."))
    asked, found, answers = ask_all(*replies, questions=WITH_A_CONVERSATION, order=order)
    assert tuple(asked) == order
    assert [(row["question_id"], row["attempt"], row["cost_usd"]) for row in answers] == [
        ("D2", 1, pytest.approx(0.102)),
        ("T1", 1, pytest.approx(0.306)),
        ("D1", 1, pytest.approx(0.102)),
    ]
    assert found["finished"]


def test_a_question_that_the_provider_did_not_answer_is_asked_again_and_each_try_stays_in_the_log(ask_all):
    """Not the empty answer of the other one: it is a result of the model."""
    _, _, (lost, empty) = ask_all(TimeoutError(), reply(""))
    _, _, (*_, refused, _) = ask_all(refusal(503), refusal(503))
    asked, _, answers = ask_all(reply("Yes."))
    assert asked == [("How do I drill a wall?",)] and answers[:2] == [lost, refused] and answers[3] == empty
    assert [(row["question_id"], row["attempt"], row["error"]) for row in answers] == [
        ("D2", 1, "TimeoutError"),
        ("D2", 2, "HTTP 503, some_code"),
        ("D2", 3, None),
        ("D1", 1, "empty reply"),
    ]
    assert all(row["wait_seconds"] >= 0 for row in answers)
    assert ask_all()[0] == []


def test_a_conversation_with_an_empty_answer_is_not_asked_again(ask_all):
    *_, (_, row, _) = ask_all(*map(reply, ("Yes.", "One.", "", "Three.", "No.")), questions=WITH_A_CONVERSATION)
    assert (row["error"], len(row["messages"])) == ("empty reply", 3)
    assert not ask_all(questions=WITH_A_CONVERSATION)[0]


def test_each_message_gives_the_language_that_the_program_wrote_in_and_an_old_log_gives_none(ask_all, tmp_path):
    french_then_english = [{"id": "T2", "messages": ["Quel est le prix de la perceuse ?", THREE[0]], "key": "64,83 €."}]
    _, _, (conversation,) = ask_all(reply("Oui."), reply("Yes."), questions=french_then_english)
    assert [message["language"] for message in conversation["messages"]] == ["fr", "en"]

    _, found, (alone,) = ask_all(reply("Yes."), questions=QUESTIONS[1:])
    path = tmp_path / found["log_file"]
    log = read_eval_log(str(path))
    for sample in log.samples:
        del sample.output.metadata["answer"]["language"]
    write_eval_log(log, str(path))
    _, (old,) = logs.read_run(path)
    assert (alone["messages"][0]["language"], old["messages"][0]["language"]) == ("en", None)


def test_a_log_from_before_the_safety_check_gives_the_same_rows(ask_all, tmp_path):
    _, found, answers = ask_all(reply(""), TimeoutError())  # no word of the AI, so nothing to check
    path = tmp_path / found["log_file"]
    log = read_eval_log(str(path))
    for sample in log.samples:
        for call in sample.output.metadata["calls"]:
            del call["is_safety_check"]
    write_eval_log(log, str(path))
    assert logs.read_run(path) == (found | {"log_sha256": hash_file(path)}, answers)


def test_a_log_from_before_the_conversations_gives_the_same_rows(ask_all, tmp_path):
    _, found, answers = ask_all(reply("Yes."), reply("No."))
    path = tmp_path / found["log_file"]
    log = read_eval_log(str(path))
    del log.eval.metadata["questions"], log.eval.metadata["questions_sha256"]
    for sample in log.samples:
        del sample.metadata["question_id"], sample.metadata["attempt"]
    write_eval_log(log, str(path))
    assert logs.read_run(path) == (found | {"log_sha256": hash_file(path)}, answers)


def test_an_old_run_that_stopped_does_not_say_which_questions_it_had(ask_all, tmp_path):
    with pytest.raises(Stop):
        ask_all(refusal(401), questions=WITH_A_CONVERSATION)
    ((found, _),) = logs.read_series(tmp_path / "2027-06")
    path = tmp_path / found["log_file"]
    log = read_eval_log(str(path))
    assert found["questions_sha256"] == hash_of(WITH_A_CONVERSATION)
    del log.eval.metadata["questions_sha256"]
    write_eval_log(log, str(path))
    assert logs.read_run(path)[0]["questions_sha256"] is None


def hash_of(questions, attempts=(1,)):
    return logs.hash_questions([logs.write_sample(line, one, "blind") for line in questions for one in attempts])


def test_a_question_that_is_asked_again_is_the_same_question():
    assert hash_of(WITH_A_CONVERSATION, attempts=(1, 2)) == hash_of(WITH_A_CONVERSATION)


@pytest.mark.parametrize(
    "questions",
    [
        [QUESTIONS[0] | {"question": "How do I drill a wall ?"}, QUESTIONS[1]],
        [QUESTIONS[0] | {"key": "The drills, 64,83 €."}, QUESTIONS[1]],
        WITH_A_CONVERSATION,
        QUESTIONS[:1],
        QUESTIONS[::-1],
    ],
    ids=["another text", "another expected answer", "a question more", "a question less", "another order"],
)
def test_other_questions_have_another_hash(questions):
    assert hash_of(questions) != hash_of(QUESTIONS)


def test_a_failed_try_is_kept_whatever_the_provider_sent(ask_all):
    odd = {"choices": [{"message": {"content": None, "tool_calls": ["search_products"]}}], "usage": "many"}
    asked, found, answers = ask_all(TimeoutError(), odd)
    assert len(asked) == 2 and found["finished"]
    assert [(row["screen"], row["error"], row["cost_usd"], row["input_tokens"]) for row in answers] == [
        (None, "TimeoutError", None, None),
        (None, "AttributeError", None, None),
    ]


def test_a_reply_without_an_answer_keeps_its_price_and_not_its_words(ask_all):
    filtered = {"model": "small-1-2512", "error": {"message": "tes***1234"}, "usage": reply("")["usage"]}
    _, _, (_, last) = ask_all(reply("Yes."), filtered)
    assert (last["screen"], last["cost_usd"]) == (None, pytest.approx(0.1))
    assert [(call["model_served"], call["output_tokens"]) for call in last["calls"]] == [("small-1-2512", 100)]


@pytest.mark.parametrize(
    "early, late",
    [((1, False), (2, False)), ((2, False), (2, True))],
    ids=["before an answer", "before the end of the log"],
)
def test_a_copy_that_is_older_than_the_last_answers_does_not_replace_them(early, late):
    def row(series, count, finished):
        return {"run_id": "r", "series": series, "log_file": f"{series}/a.eval", "finished": finished}, [{}] * count

    first, last = row("2027-06", *early), row("2027-06.bak", *late)
    assert logs.without_copies([first, last]) == logs.without_copies([last, first]) == [last]


def test_a_killed_run_goes_on_from_all_its_answers_and_counts_once(tmp_path):
    folder, asked, left = tmp_path / "2027-06", [], []

    def ask(question):
        asked.append(question)
        left.append({path.name: path.read_bytes() for path in folder.glob("*.eval")})  # what a kill leaves now
        return {"screen": f"{question} Yes.", "error": None, "wait_seconds": 1, "answer": None, "why": {}, "calls": []}

    logs.ask_all(folder, FACTS, QUESTIONS, ask)
    ((name, empty),), ((_, one_answer),) = (each.items() for each in left)
    (folder / name).write_bytes(one_answer)
    (folder / name.replace("20", "21", 1)).write_bytes(empty)  # killed again, before Inspect copied the answer
    ((killed, answers),) = logs.read_series(folder)
    assert (killed["finished"], [answer["question_id"] for answer in answers]) == (False, ["D2"])
    assert "killed" in killed["stops"][0]

    asked.clear()
    logs.ask_all(folder, FACTS, QUESTIONS, ask)
    ((found, answers),) = logs.read_series(folder)
    assert (asked, found["finished"], len(answers)) == (["Can I pay in cash?"], True, 2)
    assert [path.name for path in folder.glob("*.eval")] == [Path(found["log_file"]).name]
    assert found["run_id"] == killed["run_id"]


def test_the_same_screen_has_another_link_to_its_grades_in_another_shop():
    seen = ("Is it light?", "Yes.")
    assert len({logs.hash_screen(shop, *seen) for shop in ("a", "a", "b")}) == 2


def test_the_reader_sees_which_check_removed_a_sentence():
    reasons = [None, "amount of money", advice.POSSIBLE, advice.NOT_CHECKED]
    message = {"question": "Is it safe?", "sentences": [{"sentence": "Yes.", "removed": reason} for reason in reasons]}
    marks = ["kept", "removed", "removed by the safety check", "removed by the safety check"]
    assert logs.join_sentences([message]).splitlines()[1:] == [f"[{mark}] Yes." for mark in marks]


def test_a_sentence_that_the_filter_removed_asks_for_another_grade_only_on_a_shop_rule(ask_all):
    question = {"question": "Can I pay in cash?", "key": "The shop does not say."}
    asked = [
        question | {"id": f"R{place}", "kind": kind} for place, kind in enumerate(["shop rule"] * 2 + ["need"] * 2)
    ]
    alone, more = "I do not know.", "I do not know. It costs 12 €."
    *_, answers = ask_all(*map(reply, (alone, more, alone, more)), questions=asked)
    assert {answer["screen"] for answer in answers} == {alone}
    first, second, third, fourth = [answer["screen_sha256"] for answer in answers]
    assert first != second and third == fourth
    assert [answer["written"] for answer in answers[1:3]] == [
        "[customer] Can I pay in cash?\n[kept] I do not know.\n[removed] It costs 12 €.",
        None,
    ]


def test_a_file_that_is_not_a_log_is_named(tmp_path):
    path = tmp_path / "broken.eval"
    path.write_bytes(b"not a log")
    with pytest.raises(Stop, match=r"broken.eval cannot be read .* move it out of the folder of the runs"):
        logs.read_run(path)


def test_a_log_is_read_from_the_bytes_that_were_given_and_not_from_the_file_again(ask_all, tmp_path):
    _, found, answers = ask_all(reply("Yes."), reply("No."))
    path = tmp_path / found["log_file"]
    content = path.read_bytes()
    path.write_bytes(b"changed since")
    assert logs.read_run(path, content) == (found, answers)
