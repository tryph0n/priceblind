import json
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import tomllib
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from conftest import CATALOG, SETTINGS
from false_messages_api import call, text, thinking
from inspect_ai.log import read_eval_log

from benchmarks import basis, grade, logs, models, run, shops, ways, withdrawals
from benchmarks.repository import FOLDER
from priceblind import advice, llm
from priceblind.assistant import TOOLS, Conversation

BLOCKS = tomllib.loads(models.SETTINGS.read_text(encoding="utf-8"))["models"]
QUESTIONS = [
    {
        "id": "D2",
        "question": "How do I make a hole in a wall?",
        "amounts": ["64,83"],
        "key": "Yes, 64,83 €.",
        "kind": "price",
    },
    {"id": "D1", "question": "What fits in a drill?", "key": "Drill bits, 9,61 €."},
    {"id": "D3", "question": "Can I pay in cash?", "key": "The shop does not say."},
]
NEW_MODEL = """
[models.new]
label = "New (Example)"
model_id = "maker/new"
provider = "Example"
url = "https://api.example.com/accounts/{EXAMPLE_ACCOUNT}/v1"
name = "new-1"
key_env = "EXAMPLE_API_KEY"
options = { max_tokens = 600 }
read = 1.0
written = 4.0
pinned = true
serving = { engine = "vLLM 0.11", since = 2026-10-01 }
"""
MISTRAL_FIELDS = (
    "model messages tools tool_choice parallel_tool_calls max_tokens min_tokens temperature top_p top_k stop stream n"
    " random_seed metadata response_format presence_penalty frequency_penalty repetition_penalty logprobs top_logprobs"
    " prompt_logprobs top_prompt_logprobs prediction reasoning_effort prompt_mode guardrails prompt_cache_key"
    " service_tier watermarking safe_prompt"
)


def refused(host, sent):
    """What must be in every request, then the settings that the documentation of a provider rules out with tools.

    Read on 2026-12-26.
    """
    if not sent.get("tools", advice.is_check(sent["messages"])):  # the safety check has none, not an empty list
        yield "no tools"
    if not sent.keys() & {"max_tokens", "max_completion_tokens"}:
        yield "no limit of tokens"
    effort = sent.get("reasoning_effort")
    if host == "api.mistral.ai":  # docs.mistral.ai/openapi.yaml, docs.mistral.ai/inference/conversations/reasoning
        efforts = {"mistral-small-2603": {"none", "high"}, "mistral-large-4-0": {"low", "medium", "high"}}
        yield from sent.keys() - set(MISTRAL_FIELDS.split())
        if effort and effort not in efforts.get(sent["model"], ()):
            yield "reasoning_effort"
    if host == "api.openai.com":  # developers.openai.com/api/docs/guides/migrate-to-responses, and the API reference
        yield from sent.keys() & {"max_tokens", "temperature", "top_p"}
        if effort != "none":
            yield "tools without reasoning_effort none"
    if host == "api.grok.com":  # docs.grok.com/developers/model-capabilities/text/reasoning
        yield from sent.keys() & {"stop", "presence_penalty", "frequency_penalty"}
        if effort == "none" and sent["model"] != "grok-4.3":
            yield "reasoning_effort"


class Provider(BaseHTTPRequestHandler):
    """Plays every provider with an OpenAI-style address. The model searches once, then says one true sentence and one
    invented price.

    Then its safety check: three calls for each question.
    """

    def do_POST(self):
        host = self.path.split("/")[1]
        body = self.rfile.read(int(self.headers["Content-Length"]))
        sent = json.loads(body)
        self.server.sent.append(sent)
        self.server.bodies.append(body)
        self.server.paths.append(self.path)
        scheme, _, key = self.headers["Authorization"].partition(" ")
        if (scheme, key) != ("Bearer", "test-key-1234"):
            said = {"error": {"message": f"Incorrect API key provided: {key[:3]}***{key[-4:]}"}}
            self.reply(400 if host == "api.grok.com" else 401, said)  # docs.grok.com/docs/key-information/debugging
        elif problems := sorted(refused(host, sent)):
            self.reply(400, {"error": f"not supported: {', '.join(problems)}"})
        else:
            call = {"name": "search_products", "arguments": '{"words": "drill"}'}
            message = {"content": None, "tool_calls": [{"id": "call00001", "type": "function", "function": call}]}
            if sent["messages"][-1]["role"] == "tool":
                message = {"content": "It is on the card. It costs 12 €."}
            if advice.is_check(sent["messages"]):
                message = {"content": "OTHER"}
            usage = {"prompt_tokens": 1000, "completion_tokens": 50}
            self.reply(200, {"choices": [{"message": message, "finish_reason": "stop"}], "usage": usage})

    def reply(self, status, body):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *_):
        pass


@pytest.fixture
def provider():
    server = HTTPServer(("127.0.0.1", 0), Provider)
    server.sent, server.bodies, server.paths = [], [], []
    threading.Thread(target=server.serve_forever, args=(0.01,)).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def settings(tmp_path, provider, messages_api, monkeypatch):
    """The real models.toml plus a new block, all sent to a false provider, a key for each, and the limits."""
    path = tmp_path / "models.toml"
    text = models.SETTINGS.read_text(encoding="utf-8") + NEW_MODEL
    here = text.replace("https://api.anthropic.com/v1", messages_api.url)
    path.write_text(here.replace('"https://api', f'"http://127.0.0.1:{provider.server_port}/api'), encoding="utf-8")
    monkeypatch.setattr(models, "SETTINGS", path)
    (tmp_path / "advice.toml").write_bytes(basis.RULES.read_bytes())
    monkeypatch.setattr(basis, "RULES", tmp_path / "advice.toml")
    for block in tomllib.loads(text)["models"].values():
        monkeypatch.setenv(block["key_env"], "test-key-1234")
    monkeypatch.setenv("EXAMPLE_ACCOUNT", "0123456789abcdef")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0123456789abcdef")
    return path


@pytest.fixture
def folders(tmp_path):
    """Two shops: a folder each, and no code."""
    for name in ("tools", "more-tools"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "shop.toml").write_text(SETTINGS, encoding="utf-8")
        (tmp_path / name / "catalog.csv").write_text(CATALOG, encoding="utf-8")
        (tmp_path / name / "questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    return [tmp_path / "tools", tmp_path / "more-tools"]


@pytest.fixture
def command(tmp_path, settings, folders, monkeypatch, capsys):
    """Type the command. Return its exit status and what it displays."""

    def type_it(*words, shops=folders[:1], country="FR", series="test"):
        where = ["--shops", *map(str, shops), "--country", country, "--runs", str(tmp_path / "runs")]
        monkeypatch.setattr("sys.argv", ["run", series, "--models", *words, *where])
        status = None
        try:
            run.main()
        except SystemExit as end:
            status = end.code
        shown = capsys.readouterr()
        return status, shown.out + shown.err

    return type_it


def read(tmp_path):
    return {
        (found["model"], found["shop_id"]): (found, rows) for found, rows in logs.read_series(tmp_path / "runs/test")
    }


def test_two_models_on_two_shops_stop_go_on_and_ask_nothing_twice(command, folders, provider, tmp_path, monkeypatch):
    words = ("gpt-6-luna", "new")
    monkeypatch.setenv("EXAMPLE_API_KEY", "wrong-key-5678")
    status, _ = command(*words, shops=folders)
    assert "127.0.0.1: the key is refused, check EXAMPLE_API_KEY" in status and "5678" not in status
    assert len(provider.sent) == 3 * 3 + 1
    first = read(tmp_path)["gpt-6-luna", "tools"]

    monkeypatch.setenv("EXAMPLE_API_KEY", "test-key-1234")
    provider.sent.clear()
    assert command(*words, shops=folders)[0] is None
    assert len(provider.sent) == 3 * 3 * 3  # the three tests that were left, three questions each, three calls each
    done = read(tmp_path)
    assert done.keys() == {(model, shop) for model in words for shop in ("tools", "more-tools")}
    assert all(
        found["finished"] and [row["question_id"] for row in rows] == ["D2", "D1", "D3"]
        for found, rows in done.values()
    )
    assert done["gpt-6-luna", "tools"] == first
    assert "the key is refused" in done["new", "tools"][0]["stops"][0]

    provider.sent.clear()
    status, shown = command(*words, shops=folders)
    assert status is None and "all 3 questions are answered already" in shown
    assert not provider.sent and read(tmp_path) == done


def test_a_terminal_shows_each_answer_before_the_next_question(command, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)  # Inspect shows another screen there than in a pipe
    send, shown = llm.send, []
    monkeypatch.setattr(llm, "send", lambda *sent: shown.append(capsys.readouterr().out) or send(*sent))
    command("new")
    second_question = shown[3]  # three calls for each question
    assert "New (Example), tools: 1 of 3" in second_question


def test_ctrl_c_keeps_the_answer_that_is_being_paid_then_stops(command, provider, tmp_path, monkeypatch):
    send = llm.send

    def press(model, messages, tools):
        if "What fits in a drill?" in str(messages):
            os.kill(os.getpid(), signal.SIGINT)
            monkeypatch.setattr(llm, "send", send)
        return send(model, messages, tools)

    monkeypatch.setattr(llm, "send", press)
    status, _ = command("new")
    assert status == "Stopped from the keyboard.\nNot finished. The same command asks only what is left"
    found, rows = read(tmp_path)["new", "tools"]
    assert [(row["question_id"], len(row["calls"])) for row in rows] == [("D2", 3), ("D1", 3)]
    assert len(provider.sent) == 6 and "Stopped from the keyboard" in found["stops"][0]
    provider.sent.clear()
    assert command("new")[0] is None and len(provider.sent) == 3  # the last question only


def test_a_conversation_without_an_answer_is_said_with_its_error_and_the_same_command_asks_it_again(
    command, folders, provider, tmp_path, monkeypatch
):
    """The program itself keeps the conversation: its second message goes with the first one and its answer."""
    talk = {"id": "T1", "messages": ["What fits in a drill?", "Is it steel?", "Is it light?"], "key": "Not said."}
    (folders[0] / "questions.json").write_text(json.dumps([QUESTIONS[0], talk]), encoding="utf-8")
    send = llm.send

    def fail(model, messages, tools):
        if messages[-1]["content"] == "Is it steel?":
            raise TimeoutError
        return send(model, messages, tools)

    monkeypatch.setattr(llm, "send", fail)
    monkeypatch.setattr("priceblind.llm.time.sleep", lambda seconds: None)
    status, shown = command("new")
    assert status is None and "New (Example), tools: 2 of 2" in shown and "no answer: TimeoutError" in shown
    said = "questions without an answer: 1 (TimeoutError). The same command asks them again"
    assert said in shown and "If the same error comes back, look at it" in shown
    assert len(provider.sent) == 6  # three calls for D2, three for the first message

    monkeypatch.setattr(llm, "send", send)
    provider.sent.clear()
    status, shown = command("new")
    assert status is None and "New (Example), tools: 3 of 3" in shown and "without an answer" not in shown
    last = provider.sent[-2]  # the safety check of its answer comes after it
    typed = [message["content"] for message in last["messages"] if message["role"] == "user"]
    assert len(provider.sent) == 9 and typed == talk["messages"]
    _, rows = read(tmp_path)["new", "tools"]
    assert [(row["question_id"], row["attempt"], row["error"]) for row in rows] == [
        ("D2", 1, None),
        ("T1", 1, "TimeoutError"),
        ("T1", 2, None),
    ]
    provider.sent.clear()
    assert "all 2 questions are answered already" in command("new")[1] and not provider.sent


def test_ctrl_c_says_that_it_waits_and_a_second_one_ends_the_program_at_once():
    code = (
        "import signal, benchmarks.stop\nwith benchmarks.stop.note_interrupt():\n"
        "    for _ in range(2):\n        signal.raise_signal(signal.SIGINT)\n    print('it goes on')"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=FOLDER, capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (-signal.SIGINT, "")
    assert done.stderr.count("Stopping after this question") == 1  # not in the output, which can be a file


def test_a_paid_answer_is_kept_when_nobody_reads_the_screen_any_more(command, provider, tmp_path, monkeypatch):
    """Ctrl+C also ends the `tee` that keeps a copy of the output."""
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "w") as closed:
        monkeypatch.setattr("sys.stdout", closed)
        assert "nobody reads what this command prints" in command("new")[0]
    assert len(read(tmp_path)["new", "tools"][1]) == 1 and len(provider.sent) == 3


@pytest.mark.parametrize("names, last", [(["grok-4-3"], True), (["new"], True), (["grok-4-3", "new"], False)])
def test_the_limit_is_for_all_the_models_of_a_command(command, tmp_path, names, last):
    status, _ = command(*names, "--limit", "0.022")
    finished = {model: found["finished"] for (model, _), (found, _) in read(tmp_path).items()}
    assert finished == dict.fromkeys(names, True) | {names[-1]: last} and (status is None) == last


def test_the_provider_receives_byte_for_byte_what_the_program_alone_sends(command, folders, provider, settings):
    command("new", "--ways", "blind")
    under_test = list(provider.bodies)
    provider.bodies.clear()
    shop = shops.ShopFolder(folders[0]).open(models.load()["models"]["new"])
    for line in QUESTIONS:
        Conversation(shop, llm.ask).ask(line["question"])
    assert under_test == provider.bodies


def test_the_three_ways_ask_the_same_questions_and_only_the_program_counts_as_a_run_of_the_model(
    command, folders, provider, tmp_path
):
    on_a_rule = {"id": "L1", "question": "Can I return a drill?", "key": "30 days.", "kind": "shop rule"}
    (folders[0] / "questions.json").write_text(json.dumps([*QUESTIONS, on_a_rule]), encoding="utf-8")
    status, shown = command("new", "--ways", "blind", "given", "tags")
    before_the_first_call = shown.partition(": 1 of ")[0]
    assert status is None and "Questions to ask in all: 10, for $" in before_the_first_call
    assert "prices tags: questions to ask: 3\n" in before_the_first_call
    found = {way: logs.read_others(ways.locate(tmp_path / "runs", way), []) for way in ("blind", "given", "tags")}
    assert {way: [run["way"] for run, _ in runs] for way, runs in found.items()} == {way: [way] for way in found}
    asked = {way: [row["question_id"] for row in rows] for way, ((_, rows),) in found.items()}
    assert asked == {"blind": ["D2", "D1", "D3", "L1"], "given": ["D2", "D1", "D3"], "tags": ["D2", "D1", "D3"]}
    for way in found:
        (path,) = ways.locate(tmp_path / "runs", way).glob("test/*.eval")
        assert {sample.metadata["way"] for sample in read_eval_log(str(path)).samples} == {way}
    told = ["64,83" in json.dumps(sent["messages"], ensure_ascii=False) for sent in provider.sent]
    # Three calls for each question. The price comes with the search, and never to the safety check.
    assert told == [False] * 12 + [False, True, False] * 6
    assert [advice.is_check(sent["messages"]) for sent in provider.sent] == [False, False, True] * 10

    provider.sent.clear()
    assert "prices tags: all 3 questions are answered already" in command("new", "--ways", "tags")[1]
    assert not provider.sent


def test_a_way_whose_rules_changed_cannot_go_on(command, provider, monkeypatch):
    monkeypatch.setenv("EXAMPLE_API_KEY", "wrong-key-5678")
    command("new", "--ways", "tags")
    monkeypatch.setenv("EXAMPLE_API_KEY", "test-key-1234")
    provider.sent.clear()
    monkeypatch.setattr(ways, "hash_way", lambda way: "0" * 64)
    status, _ = command("new", "--ways", "tags")
    assert "the rules of this way to give the prices, in ways.py changed" in status and not provider.sent


def test_the_facts_of_a_run_say_what_was_tested_where_and_at_what_price(command, tmp_path):
    command("new")
    found, _ = read(tmp_path)["new", "tools"]
    expected = {
        "model_id": "maker/new",
        "model_asked": "new-1",
        "api": "openai",
        "model_options": {"max_tokens": 600},
        "model_pinned": True,
        "provider": "Example",
        "host": "127.0.0.1",
        "input_usd_per_mtok": 1.0,
        "output_usd_per_mtok": 4.0,
        "cache_read_usd_per_mtok": None,
        "price_seen_on": "2026-12-28",
        "shop_id": "tools",
        "shop_source": "private",
    }
    assert {name: found[name] for name in expected} == expected
    assert found["deployment"]["country"] == "FR" and re.fullmatch("[0-9a-f]{40}", found["program_commit"])


def test_a_shop_that_nobody_described_is_named_with_the_file_to_write_and_the_run_goes_on(command, folders):
    described, other = folders
    about = {"shop_type": "tools", "catalog_source": "WooCommerce"}
    (described / "about.json").write_text(json.dumps(about), encoding="utf-8")
    (other / "about.json").write_text('{"shop_type": ""}', encoding="utf-8")
    status, shown = command("new", shops=folders)
    [note] = [line for line in shown.splitlines() if "no later comparison will know" in line]
    assert "shop_type" in note and "catalog_source" in note and str(other / "about.json") in note
    assert shown.index(note) < shown.index(": 1 of 3") and status is None


def read_files(folder):
    """The text of all the files of a series, also of those inside a log."""
    text = ""
    for path in folder.iterdir():
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as log:
                text += "".join(log.read(name).decode() for name in log.namelist())
        else:
            text += path.read_text(encoding="utf-8")
    return text


def test_no_key_and_no_account_is_shown_or_kept_and_another_account_goes_on(command, provider, tmp_path, monkeypatch):
    send = llm.send

    def refuse(model, messages, tools):
        if "What fits in a drill?" in str(messages):
            monkeypatch.setenv("EXAMPLE_API_KEY", "wrong-key-5678")
        return send(model, messages, tools)

    monkeypatch.setattr(llm, "send", refuse)
    stopped, written = command("new"), read_files(tmp_path / "runs/test")
    assert "the key is refused" in stopped[0]
    monkeypatch.setattr(llm, "send", send)
    monkeypatch.setenv("EXAMPLE_API_KEY", "test-key-1234")
    monkeypatch.setenv("EXAMPLE_ACCOUNT", "fedcba9876543210")
    assert (finished := command("new"))[0] is None
    written += read_files(tmp_path / "runs/test")

    called = ["/api.example.com/accounts/0123456789abcdef/v1/chat/completions"] * 4
    assert provider.paths == called + ["/api.example.com/accounts/fedcba9876543210/v1/chat/completions"] * 6
    assert "How do I make a hole in a wall?" in written
    keys = ("key-1234", "key-5678", "***1234", "***5678")  # not the digits alone: a clock can hold them
    for secret in (*keys, "accounts/", "0123456789abcdef", "fedcba9876543210"):
        assert secret not in f"{stopped} {finished} {written}"


def test_no_folder_and_no_address_of_this_machine_stays_in_a_finished_series(command, tmp_path, monkeypatch):
    monkeypatch.delenv("PYTEST_CURRENT_TEST")  # with it, Inspect does not keep the address of the repository
    monkeypatch.setenv("EXAMPLE_API_KEY", "wrong-key-5678")
    command("new")
    monkeypatch.setenv("EXAMPLE_API_KEY", "test-key-1234")
    command("new")
    written = read_files(tmp_path / "runs/test").replace('": ', '":')
    assert "How do I make a hole in a wall?" in written
    for private in (str(tmp_path), str(FOLDER), os.path.expanduser("~"), "Traceback", '"revision":{'):
        assert private not in written


@pytest.mark.parametrize(
    "change, words, next_step",
    [
        (
            lambda settings, folder: replace(settings, '"new-1"', '"new-2"'),
            "name changed",
            "Put name back: the commit of this series",
        ),
        (
            lambda settings, folder: replace(folder / "questions.json", "cash", "gold"),
            "the files of the shop changed",
            "put the change back",
        ),
        (
            lambda settings, folder: replace(folder / "catalog.csv", "64.83", "64.84"),
            "the products or the settings",
            "put the change back",
        ),
        (
            lambda settings, _: replace(settings.with_name("advice.toml"), "at_most = 1", "at_most = 2"),
            "the limits in",
            "put the change back",
        ),
    ],
    ids=["model", "question", "product", "limit"],
)
def test_answers_that_cannot_be_compared_do_not_enter_the_same_run(
    command, settings, folders, provider, change, words, next_step
):
    command("new")
    provider.sent.clear()
    files = [settings, settings.with_name("advice.toml"), *folders[0].iterdir()]
    before = {path: path.read_bytes() for path in files}
    change(settings, folders[0])
    status, _ = command("new")
    assert words in status and next_step in status and not provider.sent
    for path, content in before.items():
        path.write_bytes(content)
    status, shown = command("new")
    assert status is None and "all 3 questions are answered already" in shown and not provider.sent


@pytest.mark.parametrize(
    "limit, question, program, said, calls",
    [
        ("at_most = 1", "", "p1", "All is asked", 9),
        ("at_most = 2", "", "p1", "the limits in advice.toml changed since this program asked it some of these", 0),
        ("at_most = 1", '"What fits', "p1", "the files of the shop changed since this program asked it some of", 0),
        ("at_most = 1", '"question": "', "p1", "in test: if a limit stopped them, this verdict counts only", 9),
        ("at_most = 2", '"What fits', "p2", "All is asked", 9),
    ],
    ids=["the same test", "another limit", "one reworded question", "only new questions", "another program"],
)
def test_a_run_after_which_no_model_goes_on_is_refused_before_any_call(
    command, settings, folders, provider, monkeypatch, limit, question, program, said, calls
):
    monkeypatch.setattr(basis, "hash_program", lambda: "p1")
    assert command("new")[0] is None
    provider.sent.clear()
    replace(settings.with_name("advice.toml"), "at_most = 1", limit)
    replace(folders[0] / "questions.json", question or "nothing", f"{question}Hello. ")
    monkeypatch.setattr(basis, "hash_program", lambda: program)
    status, shown = command("new", series="noon")
    assert said in f"{status} {shown}" and len(provider.sent) == calls
    assert (status is None) == bool(calls)


def test_a_second_try_of_another_way_names_the_way_in_its_refusal(command, settings, provider):
    command("new", "--ways", "tags", series="morning")
    provider.sent.clear()
    replace(settings.with_name("advice.toml"), "at_most = 1", "at_most = 2")
    status, _ = command("new", "--ways", "tags", series="noon")
    assert "new in tools, prices tags: the limits in advice.toml changed since" in status and not provider.sent


def test_a_run_too_many_is_refused_and_a_stopped_one_can_be_finished(command, provider, tmp_path):
    def number(series):
        return logs.read_series(tmp_path / "runs" / series)[0][0]["run_id"]

    command("new", series="morning")
    command("new", series="noon")
    assert "Not finished" in command("new", "--limit", "0.012", series="evening")[0]
    stopped = number("evening")
    provider.sent.clear()
    status, _ = command("new", series="night")
    assert "began all the runs of the test already, in evening, morning, noon" in status and not provider.sent
    assert command("new", series="evening")[0] is None and 0 < len(provider.sent) < 9
    assert number("evening") == stopped  # the same run after the stop on --limit
    assert len({number("morning"), number("noon"), stopped}) == 3  # two series of one model are two runs


def test_a_fourth_series_needs_a_repeat_and_each_number_has_three_series(command, provider, tmp_path):
    for series in ("morning", "noon", "evening"):
        command("new", series=series)
    provider.sent.clear()
    status, _ = command("new", series="night")
    assert "began all the runs of the test already" in status and not provider.sent
    for series in ("again-1", "again-2", "again-3"):
        assert command("new", "--repeat", "1", series=series)[0] is None
    asked = len(provider.sent)
    status, _ = command("new", "--repeat", "1", series="again-4")
    assert "began all the runs of the test already, in again-1, again-2, again-3" in status
    assert len(provider.sent) == asked
    numbers = {name: logs.read_series(tmp_path / "runs" / name)[0][0]["repeat"] for name in ("morning", "again-2")}
    assert numbers == {"morning": 0, "again-2": 1}


def move_option(settings, folder):
    replace(settings, "max_tokens = 600", "max_tokens = 700")


def move_timeout(settings, folder):
    replace(settings, "pinned = true", "pinned = true\ntimeout = 90")


def move_question(settings, folder):
    replace(folder / "questions.json", "cash", "gold")


@pytest.mark.parametrize(
    "words, change, said",
    [
        (["new", "--repeat", "2"], None, "repeat 2 needs repeat 1, and this model was never asked it in this shop"),
        (
            ["gpt-6-luna", "--repeat", "1"],
            None,
            "gpt-6-luna in tools: repeat 1 needs the round, and this model was never",
        ),
        (["new", "--repeat", "1"], move_option, "options changed since the round, in round"),
        (["new", "--repeat", "1"], move_timeout, "timeout changed since the round, in round"),
        (["new", "--repeat", "1"], move_question, "the files of the shop changed since the round, in round"),
        (
            ["new", "--repeat", "1", "--ways", "blind", "tags"],
            None,
            "new in tools, prices tags: repeat 1 needs the round, and this model was never asked it in this shop.",
        ),
    ],
    ids=[
        "number before missing",
        "model never asked",
        "option changed",
        "time limit changed",
        "shop file changed",
        "way never asked",
    ],
)
def test_a_repeat_without_its_round_or_after_a_change_is_refused_before_any_call(
    command, settings, folders, provider, words, change, said
):
    command("new", series="round")
    provider.sent.clear()
    if change:
        change(settings, folders[0])
    status, _ = command(*words, series="again")
    assert said in status and not provider.sent


def test_a_repeat_after_another_program_names_the_program_and_is_refused(command, provider, monkeypatch):
    monkeypatch.setattr(basis, "hash_program", lambda: "p1")
    command("new", series="round")
    provider.sent.clear()
    monkeypatch.setattr(basis, "hash_program", lambda: "p2")
    status, _ = command("new", "--repeat", "1", series="again")
    assert "the code of priceblind/ changed since the round" in status and "the commit of the round is " in status
    assert not provider.sent


def test_an_older_round_is_repeated_after_a_newer_program_ran(command, provider, monkeypatch):
    monkeypatch.setattr(basis, "hash_program", lambda: "p1")
    command("new", series="old-round")
    monkeypatch.setattr(basis, "hash_program", lambda: "p2")
    command("new", series="new-round")
    monkeypatch.setattr(basis, "hash_program", lambda: "p1")
    provider.sent.clear()
    assert command("new", "--repeat", "1", series="again")[0] is None and provider.sent


@pytest.mark.parametrize(
    "stop, said",
    [("not finished", "Not finished: round"), ("withdrawn", "Withdrawn: round")],
)
def test_a_repeat_needs_a_finished_run_of_its_round_that_is_not_withdrawn(command, provider, tmp_path, stop, said):
    command("new", "--limit", "0.012", series="round")
    if stop == "withdrawn":
        command("new", series="round")
        found = logs.read_others(tmp_path / "runs", [])
        withdrawals.write(tmp_path / "runs", found, found[0][0]["run_id"], "wrong shop file", None)
    provider.sent.clear()
    status, _ = command("new", "--repeat", "1", series="again")
    assert said in status and "needs a finished run of the round" in status and not provider.sent


@pytest.mark.parametrize(
    "ask, kept, second_shop, said",
    [
        (["gpt-6-luna", "--repeat", "1"], ["new"], False, "holds a run of new in tools that is the round,"),
        (["new", "--repeat", "1"], ["new"], True, "holds a run of new in tools that is the round,"),
        (
            ["new", "--repeat", "1"],
            ["new", "--ways", "tags"],
            False,
            "holds a run of new in tools, prices tags that is",
        ),
    ],
    ids=["another model", "another shop", "another way"],
)
def test_a_series_that_goes_on_under_another_number_is_refused(
    command, provider, folders, ask, kept, second_shop, said
):
    command(*kept, series="round")
    provider.sent.clear()
    status, _ = command(*ask, shops=folders[1:] if second_shop else folders[:1], series="round")
    assert said in status and "give another name of series" in status and not provider.sent


@pytest.mark.parametrize("number", ["-1", "1.5", "one"])
def test_a_repeat_that_is_not_a_whole_number_is_refused(command, provider, number):
    _, shown = command("new", "--repeat", number)
    assert "a whole number, 0 or more" in shown and not provider.sent


def test_a_repeat_that_stopped_goes_on_with_the_same_command_and_asks_only_what_is_left(command, provider, tmp_path):
    command("new", series="round")
    assert "Not finished" in command("new", "--repeat", "1", "--limit", "0.012", series="again")[0]
    stopped = logs.read_series(tmp_path / "runs/again")[0][0]["run_id"]
    provider.sent.clear()
    assert command("new", "--repeat", "1", series="again")[0] is None and 0 < len(provider.sent) < 9
    [(found, _)] = logs.read_series(tmp_path / "runs/again")
    assert (found["run_id"], found["repeat"], found["finished"]) == (stopped, 1, True)


def test_the_end_of_a_repeat_names_the_graders_and_sends_nobody_to_the_sheet_of_a_reader(command):
    command("new", series="round")
    shown = command("new", "--repeat", "1", series="again")[1]
    assert "benchmarks.graders" in shown and "benchmarks.provisional" in shown
    assert "--reader" not in shown and "benchmarks.grade " not in shown


def test_the_next_command_that_is_shown_is_for_a_reader_and_finds_the_series_and_the_keys_of_the_shop(
    command, folders, monkeypatch
):
    words = shlex.split(command("new")[1].partition("benchmarks.grade ")[2])
    monkeypatch.setattr("sys.argv", ["grade", *words])
    given = grade.read_command()
    assert given.reader == 1  # the report would show results before the reading
    assert [path.name for path in given.shops] == ["tools"] and given.shops == folders[:1]
    assert [run["model"] for run, _ in logs.find_series([given.runs], *given.series)] == ["new"]


def replace(path, old, new):
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def test_a_new_price_does_not_ask_anything_again(command, settings, provider, tmp_path):
    command("new")
    before = read(tmp_path)
    provider.sent.clear()
    replace(settings, "written = 4.0", "written = 8.0")
    assert command("new")[0] is None
    assert not provider.sent and read(tmp_path) == before


@pytest.mark.parametrize("name", BLOCKS)
def test_each_block_works_with_what_its_provider_accepts(command, messages_api, tmp_path, name):
    search = [thinking("A drill.", "signed"), call("toolu_1", "search_products", words="drill")]
    messages_api.steps = [search, [text("It is on the card. It costs 12 €.")]] * len(QUESTIONS)
    command(name)
    row = read(tmp_path)[name, "tools"][1][0]
    assert row["screen"].startswith("It is on the card.\n  [card] ")


def test_a_model_without_options_still_gets_a_limit_of_tokens(provider, monkeypatch):
    """Each block of models.toml has options, the settings file of a shop may have none."""
    monkeypatch.setenv("EXAMPLE_API_KEY", "test-key-1234")
    url = f"http://127.0.0.1:{provider.server_port}/api.example.com/v1"
    llm.ask({"url": url, "name": "new-1", "key_env": "EXAMPLE_API_KEY"}, [{"role": "user", "content": "Hi"}], TOOLS)
    assert provider.sent[0]["max_tokens"] > 0


@pytest.mark.parametrize(
    "words, problem",
    [(["--limit", "nan"], "--limit"), (["--limit", "0"], "--limit"), (["old"], "old is not in models.toml")],
    ids=["limits nothing", "nothing to spend", "unknown model"],
)
def test_a_mistake_in_the_command_is_named_before_any_call(command, provider, words, problem):
    status, shown = command("new", *words)
    assert problem in f"{status} {shown}" and not provider.sent


@pytest.mark.parametrize(
    "file, old, new, problem",
    [
        ("models.toml", "pinned = true", 'pinned = "true"', "model_pinned does not fit runs. .* Found: 'true'"),
        ("tools/about.json", '"WooCommerce"', "3", "catalog_source does not fit runs. .* Found: 3"),
    ],
    ids=["of the model", "of the shop"],
)
def test_a_fact_that_the_tables_would_refuse_for_ever_is_named_before_any_call(
    command, settings, folders, provider, tmp_path, file, old, new, problem
):
    (tmp_path / "tools/about.json").write_text('{"catalog_source": "WooCommerce"}', encoding="utf-8")
    text = (tmp_path / file).read_text(encoding="utf-8")
    (tmp_path / file).write_text(text.replace(old, new), encoding="utf-8")
    status, _ = command("new")
    assert re.match(f"new in models.toml, or {tmp_path / 'tools/about.json'}: {problem}", status) and not provider.sent


@pytest.mark.parametrize("series", ["Withdrawn", "ways"])
def test_a_series_cannot_take_the_folder_of_the_runs_that_are_left_out(command, provider, series):
    _, shown = command("new", series=series)
    assert f"{series} is a folder of runs that are left out: give another name" in shown and not provider.sent


@pytest.mark.parametrize("variable", ["EXAMPLE_API_KEY", "EXAMPLE_ACCOUNT"])
def test_a_missing_variable_is_named_before_any_call(command, provider, monkeypatch, variable):
    monkeypatch.delenv(variable)
    status, _ = command("gpt-6-luna", "new")
    assert f"new: {variable} is not set" in status and not provider.sent


@pytest.fixture
def repository(tmp_path, monkeypatch):
    """A copy of the code in its own repository, with one commit."""
    folder = tmp_path / "repository"
    for name in ("priceblind/llm.py", "benchmarks/models.toml", "docs/setup.md"):
        (folder / name).parent.mkdir(parents=True)
        (folder / name).write_text("old", encoding="utf-8")
    git(folder, "init", "-q")
    git(folder, "add", ".")
    git(folder, "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "-m", "first")
    monkeypatch.setattr("benchmarks.repository.FOLDER", folder)
    return folder


def git(folder, *words):
    subprocess.run(["git", "-C", folder, *words], check=True)


@pytest.mark.parametrize(
    "changed, mark",
    [
        ("docs/setup.md", None),
        ("priceblind/llm.py", "files changed since the commit: priceblind/llm.py"),
        ("benchmarks/new.py", "files changed since the commit: benchmarks/new.py"),
    ],
    ids=["another file", "the program", "a new file of the test"],
)
def test_a_run_with_changed_code_is_marked(repository, changed, mark):
    assert logs.mark(run.describe_program()) is None
    (repository / changed).write_text("new", encoding="utf-8")
    assert logs.mark(run.describe_program()) == mark


def test_a_copy_without_its_own_repository_is_marked(repository, monkeypatch):
    monkeypatch.setattr("benchmarks.repository.FOLDER", repository / "docs")
    assert logs.mark(run.describe_program()) == "this code is not in a commit"


def test_a_mark_stays_when_the_run_goes_on_with_clean_code(command, repository, provider, tmp_path, monkeypatch):
    (repository / "benchmarks/new.py").write_text("new", encoding="utf-8")
    monkeypatch.setenv("EXAMPLE_API_KEY", "wrong-key-5678")
    assert "MARKED, not to be published" in command("new")[1]
    (repository / "benchmarks/new.py").unlink()
    monkeypatch.setenv("EXAMPLE_API_KEY", "test-key-1234")
    command("new")
    found, _ = read(tmp_path)["new", "tools"]
    assert found["finished"] and found["changed_files"] == ["benchmarks/new.py"]
