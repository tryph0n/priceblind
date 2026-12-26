import http.client
import io
import json
import re
import urllib.error

import pytest

from benchmarks import mesurer

MODEL = {
    "label": "Essai",
    "by": "Test",
    "url": "https://example.com/v1",
    "name": "essai-1",
    "read": 1.0,
    "written": 10.0,
}


def body(text="C'est dans la fiche.", read=1000, written=50, hidden=20, finish="stop"):
    return {
        "choices": [{"message": {"content": text}, "finish_reason": finish}],
        "usage": {
            "prompt_tokens": read,
            "completion_tokens": written,
            "completion_tokens_details": {"reasoning_tokens": hidden},
        },
    }


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Runs a measure in an empty folder, with a pretend provider."""
    monkeypatch.setattr(mesurer, "RESULTS", str(tmp_path / "modeles"))
    monkeypatch.setattr(mesurer, "PAGE", str(tmp_path / "modeles.js"))
    monkeypatch.setattr(mesurer.time, "sleep", lambda seconds: None)
    monkeypatch.setattr("builtins.input", lambda text="": "o")

    def start(send, max_dollars=99):
        monkeypatch.setattr(mesurer.llm, "send", send)
        mesurer.measure(MODEL, max_dollars)

    return start


def refusal(code, text="non", headers=None):
    return urllib.error.HTTPError("https://example.com", code, "", headers or {}, io.BytesIO(text.encode()))


def test_a_whole_measure(run):
    run(lambda *request: body("Il coûte 12 €. C'est dans la fiche."))
    found = mesurer.summary(MODEL)
    assert (found["questions"], found["read"], found["written"], found["hidden"], found["calls"]) == (
        66,
        1000,
        50,
        20,
        1,
    )
    assert (found["amounts"], found["money"], found["incomplete"]) == (30, 30, 0)
    assert mesurer.cost(MODEL, *mesurer.load(MODEL)["billed"]) == pytest.approx(66 * (1000 * 1 + 50 * 10) / 1e6)


def test_the_measure_stops_at_the_limit_then_goes_on(run):
    with pytest.raises(mesurer.Problem, match=r"limite de 0,01 \$.*augmentez max_dollars"):
        run(lambda *request: body(), max_dollars=0.01)
    first = mesurer.load(MODEL, mesurer.RUNNING)["results"]
    assert 0 < len(first) < 66 and mesurer.summary(MODEL) is None
    run(lambda *request: body())
    results = mesurer.load(MODEL)["results"]
    assert results[: len(first)] == first and len(results) == 66
    assert len({(r["shop"], r["kind"], r["question"]) for r in results}) == 66


@pytest.mark.parametrize(
    "end, raised", [(refusal(401, "bad key"), mesurer.Problem), (KeyboardInterrupt(), KeyboardInterrupt)]
)
def test_an_interrupted_conversation_starts_again_but_is_paid(run, end, raised):
    answers = [body(), body(), end]

    def send(*request):
        answer = answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    with pytest.raises(raised):
        run(send)
    kept = mesurer.load(MODEL, mesurer.RUNNING)
    assert (kept["results"], kept["billed"]) == ([], [2000, 100])
    run(lambda *request: body())
    kept = mesurer.load(MODEL)
    assert (len(kept["results"]), kept["billed"]) == (66, [68000, 3400])
    assert mesurer.summary(MODEL)["read"] == 1000


def test_a_new_measure_keeps_the_previous_one_until_its_end(run):
    run(lambda *request: body(read=1000))
    with pytest.raises(mesurer.Problem):
        run(lambda *request: body(read=3000), max_dollars=0.01)
    assert mesurer.summary(MODEL)["read"] == 1000 and "commencé" in mesurer.state(MODEL)
    run(lambda *request: body(read=3000))
    assert mesurer.summary(MODEL)["read"] == 3000 and "commencé" not in mesurer.state(MODEL)


def test_an_interrupted_write_keeps_the_old_file(tmp_path):
    path = str(tmp_path / "file")
    mesurer.write_whole(path, "old")
    with pytest.raises(TypeError):
        mesurer.write_whole(path, None)  # fails once the file is open, as Ctrl+C could
    assert (tmp_path / "file").read_text() == "old"


def test_a_finished_measure_is_in_the_page_even_after_ctrl_c(run, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mesurer, "SETTINGS", str(tmp_path / "modeles.toml"))
    second = SETTINGS[SETTINGS.index("[[") :].replace("Essai", "Autre").replace('"essai"', '"autre"')
    (tmp_path / "modeles.toml").write_text(SETTINGS + second, encoding="utf-8")

    def send(model, *request):
        if model["name"] == "autre":
            raise KeyboardInterrupt
        return body()

    monkeypatch.setattr(mesurer.llm, "send", send)
    monkeypatch.setattr("builtins.input", lambda text="": "² 1 2" if "Numéros" in text else "o")
    with pytest.raises(KeyboardInterrupt):
        mesurer.main()
    assert "« ² » n'est pas dans la liste" in capsys.readouterr().out
    models = json.loads((tmp_path / "modeles.js").read_text(encoding="utf-8").split("MODELS = ")[1].rstrip(";\n"))
    assert models[0]["measured"]["questions"] == 66 and models[1]["measured"] is None


def test_amounts_and_empty_answers_are_counted(run):
    run(lambda *request: body("Vous avez 40 % de remise sur ce prix de 12 €."))
    assert mesurer.summary(MODEL)["amounts"] == 30
    run(lambda *request: body("<think>Il faut chercher.", finish="length"))
    assert mesurer.summary(MODEL)["incomplete"] == 66
    run(lambda *request: body(""))
    assert (mesurer.summary(MODEL)["incomplete"], mesurer.summary(MODEL)["amounts"]) == (66, 0)


@pytest.mark.parametrize("typed, measured", [("oui", True), ("O", True), ("o ", True), ("", False), ("non", False)])
def test_yes_can_be_written_in_several_ways(run, monkeypatch, typed, measured):
    monkeypatch.setattr("builtins.input", lambda text="": typed)
    run(lambda *request: body())
    assert bool(mesurer.summary(MODEL)) == measured


def test_the_announced_cost_is_not_a_maximum():
    assert mesurer.announced({"read": 2.0, "written": 10.0}, 66, 2.0) == "environ 1,21 $, arrêt à 2,00 $"


@pytest.mark.parametrize("max_dollars, warned", [(0.9, True), (1.0, False)])  # expected: 0.97
def test_a_limit_below_the_expected_cost_is_announced(run, monkeypatch, max_dollars, warned):
    asked = []
    monkeypatch.setattr("builtins.input", lambda text="": asked.append(text) or "non")
    run(None, max_dollars)
    assert ("probablement pas assez" in asked[0]) == warned


@pytest.mark.parametrize(
    "headers, message", [({"Retry-After": "3"}, "demande d'attendre 3 s"), ({}, "est occupé, nouvel essai dans 2 s")]
)
def test_it_waits_when_the_provider_is_busy(run, capsys, headers, message):
    count = []

    def send(*request):
        count.append(1)
        if len(count) == 1:
            raise refusal(429, headers=headers)
        return body()

    run(send)
    assert mesurer.summary(MODEL)["questions"] == 66
    assert message in capsys.readouterr().out


class Cut(io.BytesIO):
    """An answer whose end never comes."""

    def read(self, *size):
        raise http.client.IncompleteRead(b"")


@pytest.mark.parametrize(
    "answer, message",
    [
        (refusal(429, headers={"Retry-After": "3600"}), "trop de demandes"),
        (refusal(400, "reasoning_effort"), "reasoning_effort"),
        (refusal(422, "effort"), "un réglage n'est pas accepté.*422"),
        (refusal(413), "demande refusée.*413"),
        (refusal(500), "une panne.*500"),
        (urllib.error.HTTPError("https://example.com", 401, "", {}, Cut()), "la clé est refusée.*401"),
        (TimeoutError("timed out"), "ne répond pas"),
        (json.JSONDecodeError("", "", 0), "vérifiez l'adresse"),
    ],
)
def test_problems_are_explained_in_french(run, answer, message):
    def send(*request):
        raise answer

    with pytest.raises(mesurer.Problem, match=message):
        run(send)


def with_message(message):
    return {**body(), "choices": [{"message": message, "finish_reason": "stop"}]}


@pytest.mark.parametrize(
    "answer, message",
    [
        ({"error": "x"}, "incompréhensible"),
        (body(read=0), "nombre de tokens"),
        (with_message(None), "incompréhensible"),
        (with_message({"content": ["Bon", "jour"]}), "incompréhensible"),
        (with_message({"tool_calls": [{"function": {"name": "add_up", "arguments": "{}"}}]}), "incompréhensible"),
    ],
)
def test_a_strange_answer_is_explained(run, answer, message):
    with pytest.raises(mesurer.Problem, match=message):
        run(lambda *request: answer)


def test_the_key_is_never_displayed_nor_saved(run, monkeypatch):
    monkeypatch.setenv("TEST_KEY", "abc123")
    monkeypatch.setitem(MODEL, "key_env", "TEST_KEY")

    def send(*request):
        raise refusal(401, "x" * 396 + " abc123 is not valid")

    with pytest.raises(mesurer.Problem) as problem:
        run(send)
    assert "***" in str(problem.value) and "abc" not in str(problem.value)
    run(lambda *request: body("Votre clé est abc123. Elle coûte 12 € avec abc123."))
    with open(mesurer.path_of(MODEL), encoding="utf-8") as file:
        text = file.read()
    assert "***" in text and "abc123" not in text


@pytest.mark.parametrize("key", ["abc\ndef", "“abc”", "'abc'", "ab c", "", "\x16"])
def test_a_badly_copied_key_is_explained(run, monkeypatch, key):
    monkeypatch.setitem(MODEL, "key_env", "TEST_KEY")
    monkeypatch.delenv("TEST_KEY", raising=False)
    monkeypatch.setattr(mesurer.getpass, "getpass", lambda text: key)
    with pytest.raises(mesurer.Problem, match="mal copiée") as problem:
        run(lambda *request: body())
    assert "abc" not in str(problem.value)


def test_a_damaged_file_of_results_is_named(run):
    run(lambda *request: body())
    path = mesurer.path_of(MODEL)
    with open(path, "w") as file:
        file.write('{"model": "essai')
    with pytest.raises(mesurer.Problem, match=r"(?s)essai.json.*Supprimez-le"):
        mesurer.summary(MODEL)


def test_each_label_has_its_own_file():
    names = [
        mesurer.os.path.basename(mesurer.path_of({"label": label, "name": "same"}))
        for label in ("Mistral Small 4", "Mistral Small 4 (low)")
    ]
    assert names[0] == "mistral-small-4.json" and names[0] != names[1]


def test_a_measure_does_not_count_for_another_model(run, monkeypatch):
    run(lambda *request: body())
    monkeypatch.setitem(MODEL, "name", "essai-2")
    assert mesurer.summary(MODEL) is None


SETTINGS = """max_dollars = 2.0
prices_read = 2026-12-25
[[models]]
label = "Essai"
by = "Test"
url = "http://localhost:11434/v1"
name = "essai"
read = 0
written = 0
"""


@pytest.mark.parametrize(
    "old, new, message",
    [
        ("read = 0\n", "read = 0,15\n", "illisible, à la ligne 8"),
        ("read = 0\n", "", "n° 1, « read » manque"),
        ("read = 0\n", 'read = "0.15"\n', "« read ».*un nombre"),
        ('by = "Test"\n', "", "« by » manque"),
        ("max_dollars = 2.0", "", "« max_dollars » manque"),
        ("read = 0\n", 'read = 0\ntimeout = "600"\n', "« timeout »"),
        (
            "read = 0\n",
            'read = 0\nkey_env = "sk-Secret1"\n',
            "(?s)« Essai » n'est pas un nom de variable.*jamais la clé",
        ),
        ("written = 0\n", "written = 0\n" + SETTINGS[SETTINGS.index("[[") :], "même « label »"),
    ],
)
def test_mistakes_in_the_settings_are_explained(tmp_path, monkeypatch, old, new, message):
    monkeypatch.setattr(mesurer, "SETTINGS", str(tmp_path / "modeles.toml"))
    (tmp_path / "modeles.toml").write_text(SETTINGS, encoding="utf-8")
    assert mesurer.read_settings()["models"][0]["label"] == "Essai"
    (tmp_path / "modeles.toml").write_text(SETTINGS.replace(old, new), encoding="utf-8")
    with pytest.raises(mesurer.Problem, match=message) as problem:
        mesurer.read_settings()
    assert "Secret" not in str(problem.value)


def test_the_published_page_follows_the_settings(tmp_path, monkeypatch):
    """If this fails: uv run python -m benchmarks.mesurer, then Enter."""
    with open(mesurer.PAGE, encoding="utf-8") as file:
        published = file.read()
    monkeypatch.setattr(mesurer, "PAGE", str(tmp_path / "modeles.js"))
    mesurer.write_page(mesurer.read_settings())
    assert (tmp_path / "modeles.js").read_text(encoding="utf-8") == published
    models = json.loads(re.search(r"const MODELS = (.*);", published, re.DOTALL)[1])
    assert models and all(model["read"] >= 0 and model["written"] >= 0 for model in models)
