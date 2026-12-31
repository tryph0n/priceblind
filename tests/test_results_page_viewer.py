import json
import os
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading

from benchmarks import logs, private
from benchmarks.stop import Stop
from results_page import viewer

folder, answered = grading.folder, grading.answered


def link(*given):
    """The address that the code of the page gives."""
    from page_bridge import call, run_page  # here, so that its skip (no Node) hits the tests that use it only

    return run_page([call("screens/viewer-link.js", "linkToRecord", *given)])[0]


def test_the_page_links_to_each_try_of_a_log_of_the_viewer(folder, answered):
    answered("morning", "small", "Yes.", None)
    answered("morning", "small", "Yes, at the second try.")
    ((run, answers),) = logs.read_series(folder / "runs/morning")
    viewer.make_viewer(folder / "runs", [run["log_file"]], folder / "site/viewer")

    links = [link(run["log_file"], answer["question_id"], answer["attempt"]) for answer in answers]

    assert [answer["attempt"] for answer in answers] == [1, 1, 2]
    parts = [re.fullmatch(r"viewer/index\.html#/(logs/.*)/samples/sample/(.*)/1", one) for one in links]
    (name,) = {part[1] for part in parts}
    held = json.loads((folder / "site/viewer" / name).read_text(encoding="utf-8"))
    assert {unquote(part[2]) for part in parts} == {sample["id"] for sample in held["samples"]}
    first = (folder / "site/viewer/index.html").read_text(encoding="utf-8")
    assert '"abs_log_dir": "logs"' in first
    (policy,) = viewer.HEADER.findall(first)
    rules = dict(rule.split(" ", 1) for rule in policy.split("; "))
    assert rules["font-src"] == "'self' https://*.hf.co" and rules["connect-src"] == "'self'"


def test_the_viewer_does_not_describe_the_machine_when_the_log_that_it_is_made_from_does(folder, answered):
    answered("morning", "small", "Yes.", deployment={"system": "Linux", "country": "NZ"})
    ((run, _),) = logs.read_series(folder / "runs/morning")
    viewer.make_viewer(folder / "runs", [run["log_file"]], folder / "viewer")
    text = (folder / "viewer/logs" / run["log_file"]).with_suffix(".json").read_text(encoding="utf-8")
    assert run["deployment"]["country"] == "NZ" and not private.names_machine(text)
    # The clock of the machine since it was switched on: from the start of the question, less than a minute.
    assert all(event["working_start"] < 60 for sample in json.loads(text)["samples"] for event in sample["events"])


def test_the_same_logs_give_the_same_list_in_whatever_order_inspect_writes_it(tmp_path, monkeypatch):
    """`check_site` makes the viewer again, and refuses a site that differs by one byte."""

    def write(names):
        def bundle_log_dir(log_dir, output_dir, overwrite=False, fs_options=None):
            logs = Path(output_dir, "logs")
            logs.mkdir(parents=True)
            Path(output_dir, "index.html").write_text(
                f'<meta http-equiv="Content-Security-Policy" content="{viewer.POLICY}" />', encoding="utf-8"
            )
            (logs / "listing.json").write_text(json.dumps({name: {"model": name} for name in names}), encoding="utf-8")

        monkeypatch.setattr(viewer, "bundle_log_dir", bundle_log_dir)
        out = tmp_path / names
        viewer.bundle(tmp_path, out)
        return (out / "logs/listing.json").read_text(encoding="utf-8")

    listing = write("ab")
    assert listing == write("ba")
    assert json.loads(listing) == {"a": {"model": "a"}, "b": {"model": "b"}}


def test_a_log_that_hugging_face_would_keep_on_another_host_is_refused(folder, answered, monkeypatch):
    answered("morning", "small", "Yes.")
    ((run, _),) = logs.read_series(folder / "runs/morning")
    monkeypatch.setattr(viewer, "LARGEST", 1_000)
    with pytest.raises(Stop, match="on another host"):
        viewer.make_viewer(folder / "runs", [run["log_file"]], folder / "site/viewer")


@pytest.mark.parametrize("name", ["none.eval", "../one.eval"])
def test_a_log_that_is_not_in_the_folder_is_refused(tmp_path, name):
    (tmp_path / "runs").mkdir()
    (tmp_path / "one.eval").touch()
    with pytest.raises(Stop, match="is in the tables and not in"):
        viewer.make_viewer(tmp_path / "runs", [name], tmp_path / "viewer")


@pytest.mark.parametrize(
    "header",
    [
        pytest.param(f'content="{viewer.POLICY.replace("form-action", "frame-ancestors")}"', id="another-rule"),
        pytest.param("", id="no-policy"),
    ],
)
def test_a_viewer_with_another_policy_stops_the_site(header):
    with pytest.raises(Stop, match=r"viewer/index\.html: .* another content policy"):
        viewer.check_policy(f'<meta http-equiv="Content-Security-Policy" {header} />')


@pytest.mark.parametrize("text", ["font-src data:;", "font-src 'self'; font-src 'self';"])
def test_a_viewer_whose_icons_would_be_lost_online_stops_the_site(text):
    with pytest.raises(Stop, match="its icons would be lost online"):
        viewer.let_the_icons_come(text)
