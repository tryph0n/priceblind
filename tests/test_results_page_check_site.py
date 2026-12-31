import base64
import errno
import gzip
import io
import json
import os
import shutil
import socket
from pathlib import Path

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("altair", reason="needs: uv sync --group page")

import test_bench_backup as sending
from test_bench_backup import SHOP_MAIL
from test_bench_repository import commit, git

from benchmarks import basis, logs
from benchmarks.stop import Stop
from results_page import check_site, make_site, tables, viewer, weights
from results_page.data import make_data, pack, unpack, write_json
from results_page.invented.rows import a_round, a_run, an_answer, final, provisional

folder, answered, here = sending.folder, sending.answered, sending.here
published, run = sending.published, sending.run
SOMEBODY = "somebody@shop.fr"
OF_THE_PAGE = "author@page.org"
MACHINE = {"country": "FR", "cores": 8}
NOT_OURS = "it is not a file of the page on the main branch of origin, nor one of its viewer"
DESCRIBED = "it describes the machine that asked, or names this one"
UNKNOWN = "it holds what no public log has"


class Site:
    """A site made as the owner makes it, from the public copy of one log and from a page that the server holds."""

    def __init__(self, folder, here, log):
        self.folder, self.here, self.data = folder / "site", here, folder / "public"
        self.original = log.read_bytes()
        self.name = f"morning/{log.name}"
        copy = self.data / self.name
        copy.parent.mkdir(parents=True)
        copy.write_bytes(logs.without_machine(self.original))
        viewer.make_viewer(self.data, [self.name], self.folder / "viewer")
        self.log = (self.folder / "viewer/logs" / self.name).with_suffix(".json")
        for source, name, content in (
            ("results_page/site", "index.html", f"<p>By {OF_THE_PAGE}</p>".encode()),
            ("docs", "fonts/one.woff2", b"\x00\x01"),
        ):
            for path in (here / source / name, self.folder / name):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        shutil.copy(basis.RULES, here / "benchmarks")
        commit(here, "page")
        git(here, "push", "-q", "origin", "main")
        self.put_data()

    def put(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def put_json(self, text):
        """Write this text as the data of the page."""
        (self.folder / check_site.DATA).write_bytes(pack(text))

    def put_data(self, **changes):
        """Write the data of two runs, with a value in each field, then with these changes."""
        removed_sentences = [f"A longer word: x{socket.gethostname()}x"]
        first = an_answer(
            "Q1", screen=f"Write to {SHOP_MAIL}.", removed_sentences=removed_sentences, cost_usd=0.0012624000000000001
        )
        second = an_answer("Q2", cost_usd=1.5e-05)
        run, answers = a_round(10, first | final(2), second | provisional(1, ["price"]))
        data = make_data([run, a_run("stopped", finished=False)], answers, "c" * 40, grades=0)
        self.put_json(write_json(data | changes))

    def change_log(self, change):
        """Write the text of the log again, as Inspect does, after a change of what it holds."""
        held = json.loads(self.log.read_text(encoding="utf-8"))
        change(held)
        self.log.write_bytes(viewer.convert(json.dumps(held).encode(), "json", "json"))

    def replace(self, name, target):
        """Put a link in the place of this file or folder."""
        path = self.folder / name
        if path.exists():
            path.rename(self.data / "moved")
        path.symlink_to(target or self.data / "moved")


@pytest.fixture
def site(folder, here, run):
    return Site(folder, here, run("morning", f"Write to {SHOP_MAIL}.", "A drill.", deployment=MACHINE))


def test_a_site_with_only_the_page_the_public_logs_and_their_viewer_is_accepted(site):
    files = check_site.check_site(site.folder, site.data)
    there = {path.relative_to(site.folder): path.read_bytes() for path in site.folder.rglob("*") if path.is_file()}
    assert files == there


def test_a_log_that_only_older_versions_of_the_models_and_of_the_limits_explain_is_accepted(folder, here, run):
    log = run("morning", serving={"engine": "vLLM 0.11", "since": "2026-10-01"})
    settings, limits = here / "benchmarks/models.toml", here / "benchmarks/advice.toml"
    newer = settings.read_text(encoding="utf-8").replace("max_tokens = 600", "max_tokens = 900")
    served = 'serving = { engine = "vLLM 0.11", since = 2026-10-01 }\n[models.large]'
    settings.write_text(settings.read_text(encoding="utf-8").replace("[models.large]", served), encoding="utf-8")
    site = Site(folder, here, log)
    settings.write_text(newer, encoding="utf-8")
    limits.write_text(limits.read_text(encoding="utf-8").replace("2027-06-01", "2027-06-02"), encoding="utf-8")
    commit(here, "newer")
    git(here, "push", "-q", "origin", "main")
    assert site.log.relative_to(site.folder) in check_site.check_site(site.folder, site.data)


def replace_by_a_file(site):
    shutil.rmtree(site.folder)
    site.folder.touch()


def commit_a_shop_that_was_never_sent(site):
    git(site.here, "update-ref", "refs/remotes/origin/main", "origin/main~2")


def commit_a_page_that_was_never_sent(site):
    """With a tag that git reads before the branch of the server, when it gets the short name."""
    for folder in (site.here / "results_page/site", site.folder):
        (folder / "index.html").write_text("<p>New</p>", encoding="utf-8")
    commit(site.here, "new page")
    git(site.here, "tag", "origin/main")


def rename_the_folder_of_the_log(site):
    site.log.parent.rename(site.log.parent.with_name(SOMEBODY))


def write_a_mail_beside_the_data(site):
    """In the place that gzip has for the name of a file. The page and its reader pass over it."""
    file = site.folder / check_site.DATA
    content = gzip.decompress(base64.b64decode(file.read_bytes()))
    with io.BytesIO() as held:
        with gzip.GzipFile(SOMEBODY, "wb", fileobj=held, mtime=0) as out:
            out.write(content)
        file.write_bytes(base64.b64encode(held.getvalue()))


def add_a_field(site):
    """One that Inspect drops when it reads the log."""
    text = site.log.read_text(encoding="utf-8")
    site.log.write_text(text.replace("{", '{"machine": "a laptop",', 1), encoding="utf-8")


REFUSED = {
    "no-site": (lambda site: shutil.rmtree(site.folder), "the site: it is not there"),
    "a-file-as-site": (replace_by_a_file, "the site: it is not a folder that can be read"),
    "an-empty-folder": (lambda site: (site.folder / "empty").mkdir(), "one of its folders is empty"),
    "a-folder-that-is-closed": (lambda site: (site.folder / "fonts").chmod(0), "or one of its folders is not"),
    "a-link-as-site": (lambda site: site.replace(".", None), "the site: a symbolic link leads to it"),
    "a-link-to-nothing": (lambda site: site.replace("one.js", "nowhere"), "one.js: a symbolic link leads to it"),
    "a-link-to-a-folder": (lambda site: site.replace("viewer/assets", None), "viewer/assets: a symbolic link leads"),
    "another-kind-of-file": (lambda site: (site.folder / "a.eval").write_bytes(site.original), f"a.eval: {NOT_OURS}"),
    "a-page-not-committed": (lambda site: site.put("index.html", "<p>New</p>"), f"index.html: {NOT_OURS}"),
    "a-page-that-only-this-machine-holds": (commit_a_page_that_was_never_sent, f"index.html: {NOT_OURS}"),
    "a-text-as-a-font": (lambda site: site.put("fonts/one.woff2", SOMEBODY), f"fonts/one.woff2: {NOT_OURS}"),
    "a-file-beside-the-code-of-the-viewer": (lambda site: site.put("viewer/assets/a.js", ""), f"a.js: {NOT_OURS}"),
    "another-page-of-the-viewer": (lambda site: site.put("viewer/index.html", "<p>New</p>"), f"index.html: {NOT_OURS}"),
    "another-list-of-the-logs": (lambda site: site.put("viewer/logs/listing.json", "{}"), f"listing.json: {NOT_OURS}"),
    "a-name-of-somebody": (lambda site: site.put(f"{SOMEBODY}.js", ""), "a file whose name holds what must not be"),
    "the-machine-in-the-data": (lambda site: site.put_data(deployment=MACHINE), f"{check_site.DATA}: {DESCRIBED}"),
    "a-new-field-in-the-data": (
        lambda site: site.put_data(rounds=[MACHINE]),
        f"{check_site.DATA}: it does not have the fields that results_page.data writes",
    ),
    "a-field-that-is-missing-in-the-data": (
        lambda site: site.put_json("{}"),
        f"{check_site.DATA}: it does not have the fields that results_page.data writes",
    ),
    "another-thing-than-the-data": (
        lambda site: site.put_json('["a laptop"]'),
        f"{check_site.DATA}: it does not have the fields that results_page.data writes",
    ),
    "invented-rounds-in-the-data": (
        lambda site: site.put_data(is_invented=True),
        f"{check_site.DATA}: it holds rounds that nobody measured",
    ),
    "a-mail-that-only-the-page-shows": (
        lambda site: site.put_data(dataset_commit=OF_THE_PAGE),
        f"{check_site.DATA}: it holds e-mail",
    ),
    "a-mail-in-the-first-of-two-fields": (
        lambda site: site.put_json(f'{{"dataset_commit":"{SOMEBODY}","dataset_commit":1}}'),
        f"{check_site.DATA}: results_page.data does not write the same text from it",
    ),
    "a-mail-in-the-file-beside-the-data": (
        write_a_mail_beside_the_data,
        f"{check_site.DATA}: results_page.data does not write the same file from its text",
    ),
    "a-card-as-a-decimal-number": (lambda site: site.put_data(dataset_commit=4111111111111111.0), "it holds number"),
    "a-key": (lambda site: site.put_data(dataset_commit=os.environ["EXAMPLE_API_KEY"]), "the value of EXAMPLE_API_KEY"),
    "the-folder-of-the-logs": (lambda site: site.put_data(dataset_commit=str(site.data)), "a folder of this machine"),
    "the-name-of-the-machine": (
        lambda site: site.put_data(dataset_commit=f"on_{socket.gethostname()}\n"),
        f"{check_site.DATA}: {DESCRIBED}",
    ),
    "a-mail-in-a-log": (
        lambda site: site.change_log(lambda log: log["samples"][0]["metadata"].update(note=SOMEBODY)),
        "it holds e-mail (in its text)",
    ),
    "a-mail-in-the-folder-of-a-log": (rename_the_folder_of_the_log, "a file whose name holds what must not be shown"),
    "an-original-log": (
        lambda site: site.log.write_bytes(viewer.convert(site.original, "eval", "json")),
        f".json: {DESCRIBED}",
    ),
    "the-clock-of-the-machine-in-a-log": (
        lambda site: site.change_log(lambda log: log["samples"][0]["events"][0].update(working_start=90_000.5)),
        f".json: {DESCRIBED}",
    ),
    "a-field-that-inspect-does-not-know": (add_a_field, ".json: it holds more than its log"),
    "a-new-fact-on-the-run": (
        lambda site: site.change_log(lambda log: log["eval"]["metadata"].update(machine="a laptop")),
        ".json: its run holds a fact that benchmarks/schema.toml does not know",
    ),
    "names-inside-another-fact": (
        lambda site: site.change_log(lambda log: log["eval"]["metadata"].update(way=MACHINE)),
        f"{UNKNOWN}: eval.metadata.way",
    ),
    "a-field-that-inspect-knows-and-no-public-log-fills": (
        lambda site: site.change_log(lambda log: log["eval"]["dataset"].update(location="a laptop")),
        f"{UNKNOWN}: eval.dataset.location",
    ),
    "names-that-somebody-chose": (
        lambda site: site.change_log(lambda log: log["eval"].update(task_args={"laptop": None})),
        f"{UNKNOWN}: eval.task_args",
    ),
    "an-option-that-is-not-on-the-server": (
        lambda site: site.change_log(lambda log: log["eval"]["metadata"]["model_options"].update(MACHINE)),
        "no version of benchmarks/models.toml on the server has the api and options of its model",
    ),
    "another-form-of-requests-than-on-the-server": (
        lambda site: site.change_log(lambda log: log["eval"]["metadata"].update(api="anthropic")),
        "no version of benchmarks/models.toml on the server has the api and options of its model",
    ),
    "a-fact-on-what-serves-the-model": (
        lambda site: site.change_log(lambda log: log["eval"]["metadata"].update(serving=MACHINE)),
        "no version of benchmarks/models.toml on the server has the api and options of its model",
    ),
    "a-limit-that-is-not-on-the-server": (
        lambda site: site.change_log(lambda log: log["eval"]["metadata"]["limits"].update(MACHINE)),
        "no version of benchmarks/advice.toml on the server has its limits",
    ),
    "a-shop-that-is-not-on-the-server": (commit_a_shop_that_was_never_sent, "the files of its shop are not those"),
}


@pytest.mark.parametrize(("change", "said"), REFUSED.values(), ids=REFUSED)
def test_a_site_with_anything_else_or_that_cannot_be_read_is_refused(site, change, said):
    change(site)
    with pytest.raises(Stop) as stop:
        check_site.check_site(site.folder, Path(os.path.relpath(site.data)))
    shown = str(stop.value)
    assert said in shown
    assert not [one for one in (SOMEBODY, OF_THE_PAGE, os.environ["EXAMPLE_API_KEY"]) if one in shown]


def build_from(site, monkeypatch, out):
    """`build` with the page of the repository of this site, and the rounds of its log."""
    run, answers = a_round(10, an_answer("Q1", screen=f"Write to {SHOP_MAIL}.", **final(2)))
    monkeypatch.setattr(make_site, "ROOT", site.here)
    monkeypatch.setattr(tables, "load", lambda folder: ([run | {"log_file": site.name}], answers))
    monkeypatch.setattr(tables, "count_grades", lambda folder: 0)
    make_site.build(None, site.data, "c" * 40, out)


def test_build_writes_a_site_that_the_check_accepts_with_its_viewer_and_page(site, monkeypatch):
    out = site.folder.parent / "new" / "site"
    build_from(site, monkeypatch, out)
    assert (out / "index.html").read_bytes() == b"<p>By author@page.org</p>"
    assert (out / site.log.relative_to(site.folder)).is_file()
    assert json.loads(unpack((out / check_site.DATA).read_bytes()))["is_invented"] is False


@pytest.mark.parametrize(("spare", "warnings"), [pytest.param(0, 0, id="at"), pytest.param(-1, 1, id="one byte over")])
def test_build_warns_when_the_data_file_passes_its_limit_and_still_writes_it(
    site, monkeypatch, capsys, spare, warnings
):
    first, out = (site.folder.parent / name for name in ("first", "site-of-the-test"))
    build_from(site, monkeypatch, first)
    capsys.readouterr()
    size = (first / check_site.DATA).stat().st_size
    monkeypatch.setattr(weights, "DATA_LIMIT", size + spare)
    build_from(site, monkeypatch, out)
    assert (out / check_site.DATA).stat().st_size == size
    assert capsys.readouterr().err.count(f"{check_site.DATA} weighs {size} bytes") == warnings


def test_build_that_the_check_refuses_names_the_file_and_leaves_no_folder_that_it_made(site, monkeypatch):
    (site.here / "results_page/site/other.js").write_text("alert(1)", encoding="utf-8")
    out = site.folder.parent / "new" / "site"
    with pytest.raises(Stop, match=r"other\.js"):
        build_from(site, monkeypatch, out)
    assert not out.parent.exists()


def test_build_that_fails_halfway_through_mkdir_leaves_the_first_folder_and_gives_the_real_error(site, monkeypatch):
    out = site.folder.parent / "first" / ("x" * 300) / "site"
    with pytest.raises(OSError, match="name too long") as refused:
        build_from(site, monkeypatch, out)
    assert refused.value.errno == errno.ENAMETOOLONG
    assert not out.parent.parent.exists()
