import socket

import pytest
from conftest import CATALOG, SETTINGS

from priceblind import cli

MODEL = '\n[model]\nurl = "http://localhost:1/v1"\nname = "test"\nkey_env = "TEST_KEY"\n'


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Run a command of priceblind. Return the port it would serve."""
    ports = []

    def serve(app, listener):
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
        return ports[-1]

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
