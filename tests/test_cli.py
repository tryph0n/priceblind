import http.client
import io
import json
import socket
import tomllib
from pathlib import Path

import pytest
from conftest import CATALOG, SETTINGS, ScriptedModel
from fastapi.testclient import TestClient

from priceblind import cli, llm
from priceblind.assistant import Conversation
from priceblind.server import web_app

MODEL = '\n[model]\nurl = "http://localhost:1/v1"\nname = "test"\nkey_env = "TEST_KEY"\n'


@pytest.fixture
def served():
    """The apps that `run` would serve."""
    return []


@pytest.fixture
def run(tmp_path, monkeypatch, served):
    """Run a command of priceblind. Return the port it would serve, if any."""
    ports = []

    def serve(app, listener):
        served.append(app)
        ports.append(listener.getsockname()[1])
        listener.close()

    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text('log = "logs/questions.jsonl"\n' + SETTINGS + MODEL, encoding="utf-8")
    monkeypatch.setenv("TEST_KEY", "abc")
    monkeypatch.setattr(cli, "serve", serve)
    monkeypatch.setattr(cli.webbrowser, "open", lambda address: None)

    def start(command, *options):
        shop = [] if command == "demo" else [str(tmp_path / "shop.toml")]
        monkeypatch.setattr("sys.argv", ["priceblind", command, *shop, *options])
        cli.main()
        return ports[-1] if ports else None

    return start


@pytest.fixture
def taken(monkeypatch):
    """The usual port, already used by another program."""
    with socket.create_server(("127.0.0.1", 0)) as other:
        monkeypatch.setattr(cli, "PORT", other.getsockname()[1])
        yield other.getsockname()[1]


def test_the_demo_takes_another_port_and_says_so(run, taken, capsys):
    port = run("demo")
    assert port != taken and f"Open http://localhost:{port}/ " in capsys.readouterr().out


@pytest.mark.parametrize("command, chosen", [("demo", True), ("serve", True), ("serve", False)])
def test_a_port_that_is_taken_is_said_in_one_line(run, taken, tmp_path, command, chosen):
    (tmp_path / "logs").mkdir()
    with pytest.raises(SystemExit, match=rf"^Port {taken} is not available: choose another one with --port\..*$"):
        run(command, *(["--port", str(taken)] if chosen else []))


@pytest.mark.parametrize("command", ["demo", "serve"])
@pytest.mark.parametrize("host", ["::1", "192.0.2.1"])  # IPv6, and an address that belongs to nobody
def test_a_wrong_host_is_not_called_a_wrong_port(run, tmp_path, command, host):
    (tmp_path / "logs").mkdir()
    with pytest.raises(SystemExit, match=rf"^Host {host} cannot be used: .* --host\."):
        run(command, "--host", host)


def test_serve_does_not_start_without_a_key_or_a_log(run, tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="The log cannot be written"):
        run("serve", "--port", "0")
    (tmp_path / "logs").mkdir()
    assert run("serve", "--port", "0")
    monkeypatch.setenv("TEST_KEY", " ")
    with pytest.raises(SystemExit, match="variable TEST_KEY is empty"):
        run("serve", "--port", "0")
    monkeypatch.setenv("TEST_KEY", "a b")
    with pytest.raises(SystemExit, match="variable TEST_KEY has a space"):
        run("serve", "--port", "0")


@pytest.mark.parametrize(
    "command, options, status",
    [("demo", [], 200), ("demo", ["shop.toml"], 404), ("serve", [], 404)],
    ids=["the recorded demo", "the demo of a shop", "serve"],
)
def test_only_the_recorded_demo_lets_a_visitor_write_the_answer(
    run, served, tmp_path, monkeypatch, command, options, status
):
    """Nothing checks the safety of these words, so no customer must be able to send them."""
    (tmp_path / "logs").mkdir()
    monkeypatch.chdir(tmp_path)
    run(command, *options, "--port", "0")
    client = TestClient(web_app(served[-1]))
    attempt = {"question": "The Quiet One grinder is 99 €, right?", "words": "It has 15 settings."}
    assert client.post("/try", json=attempt).status_code == status
    assert ("trial" in client.get("/settings").json()) == (status == 200)  # else the page shows a form that fails


def test_serve_warns_about_what_a_customer_would_see(run, tmp_path, caplog):
    (tmp_path / "logs").mkdir()
    run("serve", "--port", "0")
    assert all(f"{setting} is not set" in caplog.text for setting in ("max_age_hours", "site", "contact"))
    caplog.clear()
    settings = (tmp_path / "shop.toml").read_text(encoding="utf-8")
    (tmp_path / "shop.toml").write_text(
        'max_age_hours = 48\nsite = "https://www.example.com"\ncontact = "Call us."\n' + settings, encoding="utf-8"
    )
    run("serve", "--port", "0")
    assert not caplog.records


@pytest.mark.parametrize(
    "options, warned",
    [
        ("options = { max_tokens = 600, temperature = 0 }", False),
        ("options = { max_completion_tokens = 600 }", False),
        ("options = { temperature = 0 }", True),
        ("options = { max_tokens = -1 }", True),
    ],
    ids=["a limit", "the other name of the limit", "none", "no real limit"],
)
def test_check_warns_about_a_model_without_a_limit_of_tokens(run, tmp_path, capsys, options, warned):
    with open(tmp_path / "shop.toml", "a", encoding="utf-8") as file:
        file.write(options)
    run("check")
    assert ("has no limit of tokens" in capsys.readouterr().out) == warned


def test_check_shows_what_the_customers_will_be_told(run, tmp_path, capsys):
    settings = tmp_path / "shop.toml"
    text = settings.read_text(encoding="utf-8").replace("Returns: 30 days.", "Returns: 30 days.\\nin their box.")
    for carrier, cost, days in [("Van", 0, "1-10"), ("Bike", 9, "1-2")]:
        text += f'[[delivery]]\ncarrier = "{carrier}"\ncost = {cost}\ndays = "{days}"\n'
    settings.write_text('contact = "Call us.\\nOn Monday."\n' + text, encoding="utf-8")
    run("check")
    text = capsys.readouterr().out
    assert [line.strip() for line in text.splitlines() if "delivery:" in line] == [
        "delivery: Courier, 14,90\u00a0€, 1 day, postcodes that start with 75",
        "delivery: Bike, 9,00\u00a0€, 1-2 days, all postcodes",
        "delivery: Van, 0,00\u00a0€, 1-10 days, all postcodes",
        "delivery: Post, 4,35\u00a0€, 3 days, all postcodes",
    ]
    assert "notice of the box: You are talking to an AI." in text
    assert "heading of the delivery list: Delivery (abroad: ask the shop first)\n" in text
    assert "info: Free delivery from 60 €. Returns: 30 days. in their box.\n" in text
    assert "contact: Call us. On Monday.\n" in text and "contact is not set" not in text


def test_check_says_that_a_heading_without_carriers_is_never_shown(run, tmp_path, capsys):
    without_carriers = SETTINGS.split("[[delivery]]")[0]
    (tmp_path / "shop.toml").write_text(f'delivers_to = "France"\n{without_carriers}', encoding="utf-8")
    run("check")
    assert "delivers_to is never shown" in capsys.readouterr().out


def test_chat_shows_the_lines_of_the_shop(run, tmp_path, monkeypatch, capsys):
    (tmp_path / "logs").mkdir()
    settings = (tmp_path / "shop.toml").read_text(encoding="utf-8")
    (tmp_path / "shop.toml").write_text('contact = "Call us."\n' + settings, encoding="utf-8")
    model = ScriptedModel("You can return it for a year.", "I do not know.")
    monkeypatch.setattr(cli, "Conversation", lambda shop: Conversation(shop, model))
    monkeypatch.setattr("sys.stdin", io.StringIO("Can I return a drill?\nWhen are you open?\n"))
    run("chat")
    text = capsys.readouterr().out
    assert "Returns: 30 days." in text and "year" not in text  # the rule, in place of the words of the AI
    assert text.count("Call us.") == 1  # under the second answer only


def test_chat_shows_the_carriers_in_the_language_of_the_question(run, tmp_path, monkeypatch, capsys):
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(cli, "Conversation", lambda shop: Conversation(shop, ScriptedModel("Voir ci-dessous.")))
    monkeypatch.setattr("sys.stdin", io.StringIO("Quels sont les frais de livraison ?\n"))
    run("chat")
    assert capsys.readouterr().out.split("  Livraison ", 1)[1].splitlines()[:3] == [
        "(à l’étranger\u00a0: demandez d’abord à la boutique)",
        "  Courier (codes postaux qui commencent par 75): 14,90\u00a0€, 1 jour",
        "  Post: 4,35\u00a0€, 3 jours",
    ]


def test_chat_shows_the_link_and_each_safety_text_under_their_product(run, tmp_path, monkeypatch, capsys):
    (tmp_path / "logs").mkdir()
    glue = "1,Glue,5,https://shop.example/glue,safety_warning:Flammable<br>Toxic,Wear gloves\n"
    rows = f"id,title,price,link,consumer_notice,consumer_notice\n{glue}2,Glue brush,3,,,\n"
    (tmp_path / "catalog.csv").write_text(rows, encoding="utf-8")
    model = ScriptedModel(("search_products", {"words": "glue"}), "The Glue [P1] or the Glue brush [P2].")
    monkeypatch.setattr(cli, "Conversation", lambda shop: Conversation(shop, model))
    monkeypatch.setattr("sys.stdin", io.StringIO("Glue?\n"))
    run("chat")
    under_glue = capsys.readouterr().out.split("  Glue |")[1].split("  Glue brush |")
    assert under_glue[0].splitlines()[1:] == [
        "    https://shop.example/glue",
        "    Warnings and safety information",
        "    Safety warning: Flammable",
        "    Toxic",
        "    Wear gloves",
    ]
    assert "safety" not in under_glue[1]


@pytest.mark.parametrize(
    "steps, card",
    [
        (
            ["The Blue gloves."],
            "  Blue gloves | 22,44\u00a0€ | Out of stock\n    In stock in another version: “Red gloves”\n",
        ),
        (
            [("search_products", {"words": "drill", "order": "dearest_first", "in_stock": True}), "See below."],
            "  Most expensive of the 2 products compared (in stock) | Cordless drill 18V | 189,37\u00a0€ | In stock\n"
            "    Compared with: “Corded drill”\n",
        ),
    ],
    ids=["the versions in stock", "the products compared"],
)
def test_chat_shows_other_products_under_the_card(run, tmp_path, monkeypatch, capsys, steps, card):
    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(cli, "Conversation", lambda shop: Conversation(shop, ScriptedModel(*steps)))
    monkeypatch.setattr("sys.stdin", io.StringIO("The blue gloves, or the best drill?\n"))
    run("chat")
    assert card in capsys.readouterr().out


def test_chat_never_shows_the_words_of_the_provider(run, tmp_path, monkeypatch):
    def cut(*_):
        raise http.client.BadStatusLine("Bearer sk-secret is wrong")

    (tmp_path / "logs").mkdir()
    monkeypatch.setattr(llm, "send", cut)
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    monkeypatch.setattr("sys.stdin", io.StringIO("A drill?\n"))
    with pytest.raises(SystemExit, match=r"^BadStatusLine: the answer of the provider is broken or cut$"):
        run("chat")


def test_check_shows_what_the_program_did_not_understand_in_the_file(run, tmp_path, capsys):
    lines = [f"{i},Cup {i},10,2 weeks,x" for i in range(120)] + [f"{i},Mug,oops,," for i in range(120, 132)]
    (tmp_path / "catalog.csv").write_text(
        "\n".join(["id,title,price,availability,shelf", *lines, ""]), encoding="utf-8"
    )
    run("check")
    text = capsys.readouterr().out
    assert "12 left out" in text and "product 121 (120): cannot read the price 'oops'" in text
    assert "120 product(s) with an availability that is not understood, like '2 weeks'" in text
    assert "columns ignored: shelf\n" in text and "max_age_hours is not set" in text


@pytest.mark.parametrize("column, count", [("consumer_notice", 1), ("safety_text", 0)])
def test_check_says_how_many_products_have_a_safety_text(run, tmp_path, capsys, column, count):
    rows = f"id,title,{column}\n1,Glue,safety_warning:Flammable\n2,Pan,\n"
    (tmp_path / "catalog.csv").write_text(rows, encoding="utf-8")
    run("check")
    assert f"  {count} with a safety text, read in consumer_notice\n" in capsys.readouterr().out


def test_check_warns_about_a_safety_text_whose_words_are_missing(run, tmp_path, capsys):
    rows = "id,title,consumer_notice\n1,Glue,safety_warning:\n2,Pan,\n"
    (tmp_path / "catalog.csv").write_text(rows, encoding="utf-8")
    run("check")
    text = capsys.readouterr().out
    assert "warning: 1 product(s) with a type of safety text but no text" in text and "0 with a safety text" in text


@pytest.mark.parametrize(
    "title, group, warned",
    [("Frying pan", "", True), ("Work gloves", "", False), ("Work gloves, S", "", False), ("Mittens", "7", False)],
    ids=["another product", "the parent of the versions", "one of the versions", "a version, says the file"],
)
def test_check_warns_about_a_product_with_the_id_of_a_group_of_others(run, tmp_path, capsys, title, group, warned):
    rows = f'id,title,size,item_group_id\n7,"{title}",,{group}\n8,Work gloves,M,7\n9,Work gloves,L,7\n'
    (tmp_path / "catalog.csv").write_text(rows, encoding="utf-8")
    run("check")
    warning = "1 product(s) with no item_group_id, whose id is the item_group_id of products with another title"
    assert (warning in capsys.readouterr().out) == warned


def test_the_report_does_not_call_missing_what_the_shop_sells(run, tmp_path, capsys):
    searches = [
        {"words": "drill", "found": 0},  # a budget too low
        {"words": "old drill", "found": 0},  # sold out
        {"words": "leather drill", "found": 0},
        {"words": "zebra", "found": 0},
    ]
    (tmp_path / "logs").mkdir()
    line = {"time": "", "searches": searches, "shown": [], "tokens": [0, 0], "seconds": 1, "removed": 0}
    (tmp_path / "logs" / "questions.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
    run("report")
    table = capsys.readouterr().out.split("no product has all these words")[1].split("Shown most often")[0]
    assert [line.split(maxsplit=1)[1] for line in table.splitlines()[1:] if line] == [
        "leather drill (nearest: Red gloves)",
        "zebra (nearest: none)",
    ]


def test_check_and_serve_both_count_the_sales_that_are_ignored(run, tmp_path, capsys, caplog):
    (tmp_path / "logs").mkdir()
    (tmp_path / "catalog.csv").write_text(
        "id,title,price,sale_price\n1,Cup,15,99\n2,Mug,20,12\n3,Plate,,8\n", encoding="utf-8"
    )
    run("check")
    assert "2 product(s) with a sale price above the normal price, or with no normal price" in capsys.readouterr().out
    run("serve", "--port", "0")
    assert "2 product(s) with a sale price above the normal price" in caplog.text


def test_the_version_is_the_one_of_the_package(monkeypatch, capsys):
    project = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    monkeypatch.setattr("sys.argv", ["priceblind", "--version"])
    with pytest.raises(SystemExit):
        cli.main()
    assert capsys.readouterr().out == f"priceblind {project['version']}\n"
