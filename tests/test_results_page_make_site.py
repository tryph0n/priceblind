"""The folder of the site, what `see` shows, and what `build` leaves when the check refuses."""

import argparse
import json
import os
from pathlib import Path

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("duckdb", reason="needs: uv sync --group bench")

from test_results_page_data import folder  # noqa: F401 (a fixture)

from benchmarks.stop import Stop
from results_page import make_site
from results_page.__main__ import read_commit
from results_page.invented.rows import a_run, an_answer, final


class Served(Exception):
    """Stops `see` where it would serve, after it made the site."""


@pytest.fixture
def seen(monkeypatch):
    """The data.json that `see` made, as read at the moment when it would serve."""
    made = {}

    def serve(site, port):
        made["data"] = json.loads((site / "data.json").read_text(encoding="utf-8"))
        made["viewer"] = (site / "viewer/index.html").read_text(encoding="utf-8")
        raise Served

    monkeypatch.setattr(make_site, "serve", serve)
    return made


def test_see_without_tables_shows_invented_rounds(seen):
    with pytest.raises(Served):
        make_site.see(None, 0)
    assert seen["data"]["is_invented"] is True


def test_see_with_tables_shows_them_with_no_band_and_no_logs(folder, seen):  # noqa: F811
    tables = folder([a_run("run1")], [an_answer(**final(2))])
    with pytest.raises(Served):
        make_site.see(tables, 0)
    assert seen["data"]["is_invented"] is False
    assert seen["data"]["answers"]["question_id"] == ["Q1"]
    assert "No full record here" in seen["viewer"]


@pytest.mark.parametrize(
    ("text", "commit"),
    [pytest.param("local", None, id="tables in no commit"), pytest.param("ab" * 20, "ab" * 20, id="a whole commit")],
)
def test_the_commit_of_the_command_is_whole_or_local(text, commit):
    assert read_commit(text) == commit


def test_a_short_commit_is_refused():
    with pytest.raises(argparse.ArgumentTypeError, match="give the 40 signs"):
        read_commit("0123456")


def test_build_does_not_write_over_a_folder_that_is_there(folder, tmp_path):  # noqa: F811
    tables = folder([a_run("run1")], [an_answer(**final(2))])
    with pytest.raises(Stop, match="there already"):
        make_site.build(tables, tmp_path, "c" * 40, tmp_path)


def test_see_on_a_port_that_is_taken_says_so():
    with make_site.serve(Path("."), 0) as taken:
        port = taken.server_port
        with pytest.raises(Stop, match=f"The port {port} is taken"):
            make_site.serve(Path("."), port)
