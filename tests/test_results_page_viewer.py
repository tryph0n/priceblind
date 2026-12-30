import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading

from benchmarks import logs
from benchmarks.stop import Stop
from results_page import viewer

folder, answered = grading.folder, grading.answered
NODE = shutil.which("node")


def link(*given):
    """The address that the code of the page gives."""
    code = "import(process.argv[1]).then((page) => console.log(page.linkToRecord(...JSON.parse(process.argv[2]))))"
    module = (Path(viewer.__file__).parent / "site/viewer-link.js").as_uri()
    command = [NODE or "node", "--eval", code, module, json.dumps(given)]
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


@pytest.mark.skipif(NODE is None and "CI" not in os.environ, reason="needs Node.js 22.7 or later")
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
    assert '"abs_log_dir": "logs"' in (folder / "site/viewer/index.html").read_text(encoding="utf-8")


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
