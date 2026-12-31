import json
import os
import shutil

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import httpx2
import test_bench_dataset as sending
import test_results_page_check_site as checking
import test_results_page_data as tabling
import test_results_page_series_to_grade as to_grading
from test_bench_dataset import FalseApi, Service, raising
from test_bench_repository import commit, git

from benchmarks import dataset as sender
from benchmarks import hub
from benchmarks.stop import Stop
from results_page import __main__ as page
from results_page import check_site, make_site, send_site
from results_page.data import pack, read_data, write_json
from results_page.invented.rows import a_round, an_answer, final, provisional

folder, answered, here = checking.folder, checking.answered, checking.here
published, run, service = checking.published, checking.run, sending.service
write_tables = tabling.folder
repository, held = to_grading.repository, to_grading.held
SPACE = "sam-bot/priceblind-tests"
RULES = b"*.zip filter=lfs diff=lfs merge=lfs -text\nfonts/one.woff2 filter=lfs diff=lfs merge=lfs -text\n"
ONLINE = {".gitattributes": RULES, "index.html": b"the page before", "old/chart.js": b"a file of the page before"}
CARD = "---\nsdk: static\napp_file: index.html\n---\n"


class History(Service):
    """The public dataset on the false server. Its last commit has the number that a site can name."""

    head = "c" * 40


class ApiOfBoth(FalseApi):
    """HfApi in front of the dataset and of the Space. The program makes one client for each of them."""

    services: dict

    def repo_info(self, repo_id, **options):
        self.service = self.services[options["repo_type"]]
        return super().repo_info(repo_id, **options)


@pytest.fixture
def space(service, monkeypatch):
    """The false server, with the Space and the page that was sent before."""
    held, history = Service(SPACE, "space"), History("sam-bot/priceblind-runs")
    held.commits, held.private, history.private = [ONLINE], False, False
    monkeypatch.setattr(ApiOfBoth, "services", {"space": held, "dataset": history}, raising=False)
    monkeypatch.setattr(hub, "HfApi", ApiOfBoth)
    return held


@pytest.fixture
def dataset(space, write_tables):
    """The public dataset. `dataset.hold(grade)` puts tables in it, and returns the data file that they give."""
    held = ApiOfBoth.services["dataset"]

    def hold(grade):
        run, answers = a_round(10, an_answer("Q1") | grade)
        place = write_tables([run], answers)
        held.change({sender.TABLES[name]: (place / f"{name}.parquet").read_bytes() for name in sender.TABLES})
        return write_json(read_data(place, held.head))

    held.hold = hold
    return held


@pytest.fixture
def site(folder, here, run, dataset):
    """A site that the check accepts, made from the tables of the dataset, with the card that the project publishes."""
    made = checking.Site(folder, here, run())
    made.put_json(dataset.hold(provisional(1)))
    for place in (here / check_site.SOURCE, made.folder):
        shutil.copy(make_site.ROOT / check_site.SOURCE / "README.md", place)
    commit(here, "card")
    git(here, "push", "-q", "origin", "main")
    return made


@pytest.fixture
def send(site, monkeypatch, capsys):
    """Type the command. Return its exit status and what it displays."""

    def type_it(*words):
        place = ["--site", str(site.folder), "--logs", str(site.data)]
        monkeypatch.setattr("sys.argv", ["results_page", "send", *place, *words])
        status = None
        try:
            page.main()
        except SystemExit as end:
            status = end.code
        return status, capsys.readouterr().out

    return type_it


@pytest.mark.parametrize(
    ("spoil", "problem"),
    [
        pytest.param(lambda site: site.put("notes.txt", "a note"), f"notes.txt: {checking.NOT_OURS}", id="the check"),
        pytest.param(lambda site: site.put_data(dataset_commit=None), "for this machine only", id="--commit local"),
        pytest.param(lambda site: site.data.rename(site.data.with_name("moved")), "is not a folder", id="no logs"),
    ],
)
def test_a_site_that_must_not_be_published_stops_before_the_server_is_asked_anything(
    site, send, space, dataset, spoil, problem
):
    spoil(site)
    status, _ = send("--public")
    assert problem in status and status.endswith("\nNothing was sent")
    assert not dataset.tokens and not space.tokens and space.commits == [ONLINE]


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param(lambda dataset: dataset.hold(final(2)), "is not what the tables of", id="another grade"),
        pytest.param(
            lambda dataset: setattr(dataset, "head", "d" * 40), f"the last one is {'d' * 40}", id="a new commit"
        ),
        pytest.param(
            lambda dataset: [dataset.delete(name) for name in sender.TABLES.values()],
            "priceblind-runs/tables/runs.parquet is not there",
            id="no tables",
        ),
    ],
)
def test_a_site_with_other_tables_than_the_dataset_sends_nothing(send, space, dataset, change, problem):
    change(dataset)
    status, _ = send("--public")
    assert problem in status and status.endswith("\nNothing was sent")
    assert dataset.tokens and not space.tokens and space.commits == [ONLINE]


def test_the_space_gets_in_one_commit_the_bytes_of_the_check_and_loses_the_page_before(site, send, space):
    checked = {
        path.relative_to(site.folder).as_posix(): path.read_bytes() for path in site.folder.rglob("*") if path.is_file()
    }
    space.when_asked = lambda: site.put("index.html", "changed after the check")
    status, shown = send("--public")
    assert status is None and "in the commit commit-2" in shown
    assert len(space.commits) == 2 and space.files == checked | {".gitattributes": RULES}
    space.when_asked = lambda: None
    (site.folder / "index.html").write_bytes(checked["index.html"])
    status, _ = send("--public")
    assert "holds this site already" in status and status.endswith("\nNothing was sent") and len(space.commits) == 2


def test_without_the_word_public_the_command_says_what_would_change_and_sends_nothing(site, send, space):
    status, shown = send()
    first, added, replaced, gone, last = shown.replace(":\n", ": ").split("\n\n")
    assert status is None and first == f"What changes in {SPACE}, which is public"
    assert added.startswith("Added: ") and "\nviewer/index.html  " in added and "\nindex.html  " not in added
    assert replaced == "Replaced: index.html  0.0 kB" and gone == "Taken away: old/chart.js"
    assert last.startswith("Nothing was sent.") and space.commits == [ONLINE]


def test_answers_to_grade_leave_and_the_command_says_that_the_dataset_does_not_have_them(held, site, send, space):
    (site.folder / check_site.TO_GRADE).write_bytes(pack(write_json(held)))
    status, shown = send("--public")
    assert status is None and check_site.TO_GRADE.as_posix() in space.files
    assert f"{check_site.TO_GRADE} holds answers that wait for their grades. Their runs are not in" in shown
    assert not [name for name in ("evening", "small", "Small") if name in shown]


def test_a_send_that_is_cut_leaves_the_page_before_it_online(send, space):
    space.before_commit = raising(httpx2.ReadError("cut"))
    status, _ = send("--public")
    assert f"The copy stopped (ReadError). {SPACE} is as it was" in status and "Nothing was sent" not in status
    assert space.commits == [ONLINE]


def whole(**changes):
    """The files of a small whole site, with these changes. None: the file is not there."""
    files = {
        "README.md": CARD.encode(),
        "index.html": b"",
        "page.js": b"",
        check_site.DATA.as_posix(): pack(json.dumps({"dataset_commit": "c" * 40})),
        "viewer/index.html": b"",
    }
    return {name: content for name, content in (files | changes).items() if content is not None}


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        pytest.param({"index.html": None}, "has no index.html", id="a file is missing"),
        pytest.param(
            {"README.md": CARD.replace("sdk", "app_build_command: make\nsdk").encode()},
            "no app_build_command",
            id="Hugging Face would build it",
        ),
        pytest.param({"README.md": CARD.replace("static", "docker").encode()}, "sdk: static", id="a program"),
        pytest.param({"README.md": CARD.replace("index", "other").encode()}, "app_file: index", id="another page"),
        pytest.param({"page.js": b" " * 10_000_001}, "page.js has more than 10 MB", id="large"),
    ],
)
def test_a_site_that_would_not_work_in_the_space_is_refused(changes, problem):
    assert send_site.check_whole(whole()) == "c" * 40
    with pytest.raises(Stop, match=problem):
        send_site.check_whole(whole(**changes))


@pytest.mark.parametrize(
    ("files", "names", "problem"),
    [
        pytest.param(
            {".gitattributes": b"*.txt filter=lfs diff=lfs merge=lfs -text\n"},
            [SPACE],
            f"keeps {check_site.DATA} on another host",
            id="a rule on the data",
        ),
        pytest.param({".gitattributes": b"*.js filter=lfs\n"}, [SPACE], "keeps page.js on another", id="on a script"),
        pytest.param({"viewer/.gitignore": b"logs\n"}, [SPACE], "holds viewer/.gitignore", id="files left out"),
        pytest.param({}, [SPACE, "sam-bot/other"], f"{SPACE} is now sam-bot/other", id="another name"),
    ],
)
def test_a_space_where_the_page_would_not_be_whole_is_refused(space, files, names, problem):
    space.change(files)
    space.names = names
    with pytest.raises(Stop, match=problem):
        send_site.compare(whole())
