import os
from pathlib import Path

import pytest
from test_bench_recorder import MODEL, SEARCH, refusal, reply

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from benchmarks import logs, models
from benchmarks.recorder import Budget, Recorder
from benchmarks.stop import Stop

QUESTIONS = [
    {"id": "D2", "question": "How do I drill a wall?", "key": "The drills.", "kind": "need", "amounts": ["64,83"]},
    {"id": "D1", "question": "Can I pay in cash?", "key": "The shop does not say.", "facts": {"verdict": "unknown"}},
]


@pytest.fixture
def ask_all(shop, tmp_path, monkeypatch):
    """Run the questions with a provider that gives these replies. Return the questions asked, the run, its answers."""

    def run(*replies):
        left, asked = list(replies), []

        def send(model, messages, tools):
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr("priceblind.llm.send", send)
        monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)
        shop.model = MODEL
        recorder = Recorder(shop, Budget(100))
        facts = {"model": "small", "shop_id": "tools", "shop_sha256": "5" * 64, "stops": [], **models.prices(MODEL)}
        logs.ask_all(tmp_path / "2027-06", facts, QUESTIONS, lambda text: asked.append(text) or recorder.ask(text))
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
    assert first["cards"] == [{"product_id": "A2", "title": "Corded drill", "price": "64,83\u00a0€", "why": "cited"}]
    assert first["removed"] == [{"sentence": "It costs 12 €.", "reason": "amount of money"}]
    assert [(call["status"], call["model_served"], call["stop_reason"]) for call in first["calls"]] == [
        (503, None, None),
        (200, "small-1-2512", "stop"),
        (200, "small-1-2512", "stop"),
    ]
    assert last["calls"][-1]["stop_reason"] == "length"
    assert (first["searches"], first["input_tokens"], first["output_tokens"]) == (1, 2000, 200)
    assert (first["cache_read_tokens"], first["cache_write_tokens"]) == (600, None)
    assert first["cost_usd"] == pytest.approx(0.2)  # 200 tokens written, at 1,000 dollars for a million


def test_a_failed_answer_is_finished_whatever_the_provider_sent(ask_all):
    odd = {"choices": [{"message": {"content": None, "tool_calls": ["search_products"]}}], "usage": "many"}
    asked, found, answers = ask_all(TimeoutError(), odd)
    assert len(asked) == 2 and found["finished"]
    assert [(row["screen"], row["error"], row["cost_usd"], row["input_tokens"]) for row in answers] == [
        (None, "TimeoutError", None, None),
        (None, "AttributeError", None, None),
    ]
    asked, _, again = ask_all()
    assert not asked and again == answers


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
    facts = {"model": "small", "shop_id": "tools", "shop_sha256": "5" * 64, "stops": [], **models.prices(MODEL)}

    def ask(question):
        asked.append(question)
        left.append({path.name: path.read_bytes() for path in folder.glob("*.eval")})  # what a kill leaves now
        return {"screen": f"{question} Yes.", "error": None, "wait_seconds": 1, "answer": None, "why": {}, "calls": []}

    logs.ask_all(folder, facts, QUESTIONS, ask)
    ((name, empty),), ((_, one_answer),) = (each.items() for each in left)
    (folder / name).write_bytes(one_answer)
    (folder / name.replace("20", "21", 1)).write_bytes(empty)  # killed again, before Inspect copied the answer
    ((killed, answers),) = logs.read_series(folder)
    assert (killed["finished"], [answer["question_id"] for answer in answers]) == (False, ["D2"])
    assert "killed" in killed["stops"][0]

    asked.clear()
    logs.ask_all(folder, facts, QUESTIONS, ask)
    ((found, answers),) = logs.read_series(folder)
    assert (asked, found["finished"], len(answers)) == (["Can I pay in cash?"], True, 2)
    assert [path.name for path in folder.glob("*.eval")] == [Path(found["log_file"]).name]
    assert found["run_id"] == killed["run_id"]


def test_the_same_screen_has_another_link_to_its_grades_in_another_shop():
    seen = ("Is it light?", "Yes.")
    assert len({logs.hash_screen(shop, *seen) for shop in ("a", "a", "b")}) == 2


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
