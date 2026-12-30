import inspect
import io
import json
import os
import secrets
import shutil
import tempfile
import traceback
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import duckdb
import httpx2
import test_bench_backup as checking
import test_bench_grade as grading
import test_bench_graders as grading_by_ai
from huggingface_hub import CommitOperationAdd, CommitOperationDelete, DatasetCard, HfApi
from huggingface_hub.errors import GatedRepoError, HfHubHTTPError, RepositoryNotFoundError
from inspect_ai.log import read_eval_log
from test_bench_backup import NOTE, SHOP_MAIL, put_replies
from test_bench_grade import BITS, FULL, NO_IDEA, grade_provisionally
from test_bench_graders import line_of_a_reply

from benchmarks import backup, dataset, history, hub, logs, shops
from benchmarks.stop import Stop

folder, answered, command, read_as = grading.folder, grading.answered, grading.command, grading.read_as
settings = grading_by_ai.settings
here, published, run = checking.here, checking.published, checking.run
NAME = "someone/history"
PUBLICLY = ("--public", "--send", NAME)
MACHINE = {"system": "Linux", "machine": "x86_64", "cores": 43214321, "memory_gb": 87658765, "country": "NZ"}
MADE = {".gitattributes", "README.md", "tables/runs.parquet", "tables/answers.parquet", "tables/grades.parquet"}
WITHDRAWAL = {"withdrawn_on": "2027-07-01", "withdrawn_reason": "An old catalogue", "replaced_by": None}


class Service:
    """The false server: a dataset or a Space, the files of each of its commits, and the tokens that it was shown."""

    def __init__(self, name=NAME, kind="dataset"):
        self.private, self.commits, self.tokens = True, [{".gitattributes": b""}], []
        self.kind = kind
        self.names = [name]  # the last one is that of today, and the server still answers to the others
        # What takes place on the server or on the way, at four moments of a copy.
        self.when_asked = self.during_download = self.before_commit = self.after_commit = lambda: None

    @property
    def files(self):
        return self.commits[-1]

    @property
    def head(self):
        return f"commit-{len(self.commits)}"

    def change(self, files):
        self.commits.append(self.files | files)

    def delete(self, name):
        self.commits.append({one: content for one, content in self.files.items() if one != name})


class FalseApi:
    """HfApi in front of the false server."""

    service: Service

    def __init__(
        self, endpoint=None, token=None, library_name=None, library_version=None, user_agent=None, headers=None
    ):
        self.token = token

    def repo_info(
        self,
        repo_id,
        *,
        revision=None,
        repo_type=None,
        timeout=None,
        files_metadata=False,
        expand=None,
        token=None,
    ):
        self.service.tokens.append(token or self.token)
        self.service.when_asked()
        if repo_id not in self.service.names or repo_type != self.service.kind:
            raise fail(404, RepositoryNotFoundError)
        siblings = [SimpleNamespace(rfilename=name) for name in self.service.files]
        return SimpleNamespace(
            id=self.service.names[-1], private=self.service.private, sha=self.service.head, siblings=siblings
        )

    def snapshot_download(
        self,
        repo_id,
        *,
        repo_type=None,
        revision=None,
        cache_dir=None,
        local_dir=None,
        etag_timeout=10,
        force_download=False,
        token=None,
        local_files_only=False,
        allow_patterns=None,
        ignore_patterns=None,
        max_workers=8,
        tqdm_class=None,
        dry_run=False,
    ):
        self.service.tokens.append(token or self.token)
        assert repo_id in self.service.names and (repo_type, revision) == (self.service.kind, self.service.head)
        for name, content in self.service.files.items():
            put(Path(local_dir) / name, content)
        self.service.during_download()

    def create_commit(
        self,
        repo_id,
        operations,
        *,
        commit_message,
        commit_description=None,
        token=None,
        repo_type=None,
        revision=None,
        create_pr=None,
        num_threads=5,
        parent_commit=None,
        run_as_future=False,
    ):
        self.service.tokens.append(token or self.token)
        self.service.before_commit()
        assert repo_id in self.service.names and repo_type == self.service.kind
        if parent_commit != self.service.head:
            raise fail(412)
        added = {one.path_in_repo: one.path_or_fileobj for one in operations if isinstance(one, CommitOperationAdd)}
        gone = {one.path_in_repo for one in operations if isinstance(one, CommitOperationDelete)}
        assert gone <= self.service.files.keys() and len(added) + len(gone) == len(operations)
        kept = {name: content for name, content in self.service.files.items() if name not in gone}
        self.service.commits.append(kept | added)
        self.service.after_commit()
        return SimpleNamespace(oid=self.service.head)


def fail(status, kind=HfHubHTTPError):
    """An error of the server. Its text quotes the request, as those of the real one can."""
    request = httpx2.Request("POST", "https://huggingface.co")
    return kind(f"Refused: {os.environ[hub.TOKEN]}", response=httpx2.Response(status, request=request))


def raising(error):
    def stop():
        raise error

    return stop


def put(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


@pytest.fixture
def service(monkeypatch):
    """The false server in place of the real one, for a machine that has a login too."""
    monkeypatch.setattr(FalseApi, "service", Service(), raising=False)
    monkeypatch.setattr(hub, "HfApi", FalseApi)
    monkeypatch.setenv("HF_TOKEN", "the login of this machine")
    monkeypatch.setenv(hub.TOKEN, f"hf_{secrets.token_hex(16)}")
    return FalseApi.service


@pytest.fixture
def send(service, folder, monkeypatch, capsys):
    """Type the command. Return its exit status and all that it displays, which never holds the token."""

    def type_it(*series, to=("--send", NAME)):
        monkeypatch.setattr("sys.argv", ["backup", *series, "--data", str(folder), *to])
        token, status, trace = os.environ.get(hub.TOKEN), None, ""
        try:
            backup.main()
        except SystemExit as end:
            status, trace = end.code, "".join(traceback.format_exception(end))
        shown = capsys.readouterr().out + trace
        assert not token or token not in shown
        return status, shown

    return type_it


@pytest.fixture
def withdraw(folder):
    """Write the file of a withdrawn run. Return its name in the data."""

    def write(series, **said):
        [(found, _)] = logs.read_series(folder / "runs" / series)
        name = f"runs/withdrawn/{found['run_id']}.json"
        put(folder / name, json.dumps(WITHDRAWAL | said).encode())
        return name

    return write


def ask(files, query):
    """The rows of a query on the tables of the dataset, with {runs}, {answers} and {grades} in place of the files."""
    with tempfile.TemporaryDirectory() as folder:
        for name in history.TABLES:
            put(Path(folder) / f"{name}.parquet", files[f"tables/{name}.parquet"])
        return duckdb.sql(query.format(**{name: f"'{folder}/{name}.parquet'" for name in history.TABLES})).fetchall()


@pytest.mark.parametrize("name", ["__init__", "repo_info", "snapshot_download", "create_commit"])
def test_the_false_service_has_the_calls_of_the_real_one(name):
    false, real = (inspect.signature(getattr(api, name)).parameters.values() for api in (FalseApi, HfApi))
    public = [(one.name, one.kind, one.default) for one in real if not one.name.startswith("_")]
    assert [(one.name, one.kind, one.default) for one in false] == public


def test_without_the_option_the_service_is_asked_nothing(run, send, service):
    run()
    status, shown = send("morning", to=())
    assert status is None and "Nothing was sent" in shown
    assert not service.tokens and len(service.commits) == 1


def test_with_no_series_and_no_dataset_the_service_is_asked_nothing(send, service):
    assert send(to=())[0] == 2 and not service.tokens


def test_a_copy_is_one_commit_of_the_bytes_that_were_read_and_of_tables_made_from_them(run, send, service):
    path = run()
    content = path.read_bytes()
    service.when_asked = lambda: path.write_bytes(b"another log")
    status, shown = send("morning")
    assert status is None and f"in {NAME}, which is private, in the commit commit-2" in shown
    assert len(service.commits) == 2 and service.files.keys() == MADE | {f"runs/morning/{path.name}"}
    assert service.files[f"runs/morning/{path.name}"] == content
    screens = "SELECT log_file, screen FROM {runs} JOIN {answers} USING (run_id) ORDER BY question_id DESC"
    assert ask(service.files, screens) == [(f"morning/{path.name}", BITS), (f"morning/{path.name}", NO_IDEA)]
    assert set(service.tokens) == {os.environ[hub.TOKEN]}


def list_subsets(service):
    card = DatasetCard(service.files["README.md"].decode())
    subsets = card.data.to_dict()["configs"]
    assert [one["config_name"] for one in subsets if one.get("default")] == ["answers"]
    return {one["config_name"]: one["data_files"] for one in subsets}


def test_a_table_is_a_subset_in_the_card_of_the_dataset_once_it_has_a_row(run, read_as, send, service):
    run()
    send("morning")
    filled = {name: [{"split": "test", "path": f"tables/{name}.parquet"}] for name in ("runs", "answers")}
    assert list_subsets(service) == filled and "tables/grades.parquet" in service.files
    read_as("1", {"": FULL}, "morning")
    send()
    assert list_subsets(service) == filled | {"grades": [{"split": "test", "path": "tables/grades.parquet"}]}


def read_all(files):
    """All the words of these files, unpacked."""
    for name, content in files.items():
        if name.endswith(".eval"):
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                yield from (archive.read(one).decode() for one in archive.namelist())
        elif not name.endswith(".parquet"):
            yield content.decode()
    for name in history.TABLES:
        yield str(ask(files, f"FROM {{{name}}}"))


def test_nothing_of_a_shop_from_elsewhere_is_sent(run, read_as, withdraw, send, service, folder, monkeypatch):
    run()
    questions = folder / "tools/questions.json"
    public = questions.read_text(encoding="utf-8")
    lamp = {"id": "D3", "question": "How much is the hidden lamp?", "key": "The hidden lamp is 5 €."}
    questions.write_text(json.dumps([lamp]), encoding="utf-8")
    run("evening", "Our hidden lamp is 6 €.", shop_id="hidden_shop")
    questions.write_text(public, encoding="utf-8")
    read_as("1", {"lamp": [*FULL[:4], "A hidden note"], "": [*FULL[:4], NOTE]}, "morning", "evening")
    withdraw("evening", withdrawn_reason="A hidden reason")
    monkeypatch.setattr("sys.argv", ["history", "--data", str(folder), "--shops", str(folder / "tools")])
    history.main()
    here = {name: (folder / name).read_bytes() for name in MADE if name.startswith("tables/")}
    assert "hidden" in "".join(read_all(here))
    assert send("morning")[0] is None
    sent = "\n".join(read_all(service.files))
    assert "hidden" not in sent and NOTE in sent
    assert ask(service.files, "SELECT series FROM {runs}") == [("morning",)]


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param({"private": False}, f"{NAME} is public: everybody can read all that it holds", id="public"),
        pytest.param({"private": None}, f"{NAME} does not say if it is private", id="maybe public"),
        pytest.param({"head": None}, "does not say its last commit", id="no commit to put this one after"),
        pytest.param(
            {"when_asked": raising(httpx2.ConnectError("no network"))}, "cannot be read (ConnectError)", id="no network"
        ),
    ],
)
def test_a_dataset_that_is_not_surely_private_and_known_gets_nothing(run, send, service, monkeypatch, change, problem):
    run()
    for name, value in change.items():
        monkeypatch.setattr(Service if name == "head" else service, name, value)
    status, _ = send("morning")
    assert problem in status and status.endswith("\nNothing was sent") and len(service.commits) == 1


def test_a_dataset_that_does_not_exist_is_not_created(run, send, service):
    run()
    status, _ = send("morning", to=("--send", "someone/other"))
    assert "There is no dataset someone/other, or this token cannot see it, or the token is wrong" in status
    assert status.endswith("\nNothing was sent") and len(service.commits) == 1


@pytest.mark.parametrize("value", [None, ""], ids=["missing", "empty"])
def test_without_its_token_the_login_of_this_machine_is_not_used(run, send, service, monkeypatch, value):
    run()
    monkeypatch.delenv(hub.TOKEN) if value is None else monkeypatch.setenv(hub.TOKEN, value)
    status, _ = send("morning")
    assert f"{hub.TOKEN} is not set" in status and status.endswith("\nNothing was sent")
    assert not service.tokens


def test_a_run_that_the_dataset_holds_is_not_sent_again(run, send, service):
    path = run()
    send("morning")
    status, _ = send("morning")
    assert f"runs/morning/{path.name}\n\nThe dataset holds these runs already" in status
    assert status.endswith("\nNothing was sent") and len(service.commits) == 2


def test_a_run_that_was_asked_again_after_its_copy_stops_each_copy_and_nothing_says_to_delete(
    run, send, service, folder
):
    """The new log has another name, and another machine can have asked again too: nothing says which log is right."""
    path = run()
    send("morning")
    path.rename(path.with_name(f"2026-06-22T08-00-00-00-00_{path.name.partition('_')[2]}"))
    for series in (["morning"], []):
        status, _ = send(*series)
        assert f"runs/morning/{path.name}\n\nThe dataset holds these files, and this machine does not" in status
        assert "answers that the other lacks" in status and "must look at both" in status
        assert "delete" not in status and status.endswith("\nNothing was sent") and len(service.commits) == 2


def test_the_same_run_under_another_name_is_refused(run, send, service, folder):
    path = run()
    send("morning")
    shutil.copytree(path.parent, folder / "runs/copy")
    status, _ = send("copy")
    assert "would hold the same run twice" in status and len(service.commits) == 2


def test_a_log_that_is_not_the_same_in_the_dataset_stops_the_copy_without_the_advice_to_pay_again(run, send, service):
    path = run()
    send("morning")
    name = f"runs/morning/{path.name}"
    service.change({name: path.read_bytes()[:100]})
    run("evening")
    status, _ = send("evening")
    assert f"{name}\n\nThese files are not the same in the dataset and on this machine" in status
    assert "paid" not in status and status.endswith("\nNothing was sent") and len(service.commits) == 3


def test_files_of_the_dataset_that_do_not_all_arrive_give_no_tables(run, send, service, monkeypatch):
    run()
    send("morning")
    run("evening")
    monkeypatch.setattr(FalseApi, "snapshot_download", lambda *given, **more: None)
    status, _ = send("evening")
    assert "did not all arrive, such as " in status and len(service.commits) == 2


@pytest.mark.parametrize(
    ("error", "way"),
    [
        pytest.param(lambda: httpx2.ReadError("cut"), "(ReadError). Try again", id="lost network"),
        pytest.param(
            lambda: fail(403, GatedRepoError), "(GatedRepoError 403). This token has no access", id="access on request"
        ),
    ],
)
def test_files_of_the_dataset_that_cannot_be_read_stop_the_copy_with_the_right_advice(
    run, send, service, monkeypatch, error, way
):
    run()
    monkeypatch.setattr(FalseApi, "snapshot_download", lambda *given, **more: raising(error())())
    assert way in send("morning")[0] and len(service.commits) == 1


def test_a_dataset_renamed_during_the_copy_is_given_with_its_new_name(run, send, service):
    run()
    service.after_commit = lambda: service.names.append("someone/renamed")
    status, shown = send("morning")
    assert status is None and "in someone/renamed, which is private" in shown


def test_another_copy_at_the_same_time_stays_whole_and_stops_this_one(run, send, service):
    run()
    service.before_commit = lambda: service.change({"runs/noon/other.eval": b"a log"})
    status, _ = send("morning")
    assert f"HfHubHTTPError 412), and {NAME} has a new commit" in status and "Nothing was sent" not in status
    assert service.files == {".gitattributes": b"", "runs/noon/other.eval": b"a log"}


@pytest.mark.parametrize(
    ("stop", "problem"),
    [
        pytest.param(KeyboardInterrupt, "Stopped from the keyboard", id="Ctrl+C"),
        pytest.param(lambda: httpx2.ReadError("cut"), "The copy stopped (ReadError)", id="lost network"),
        pytest.param(lambda: fail(403), "This token cannot write to it", id="a token that only reads"),
    ],
)
def test_a_copy_that_stops_leaves_the_dataset_as_it_was_and_can_start_again(run, send, service, stop, problem):
    path = run()

    def cut():
        raise stop()

    service.before_commit = cut
    status, _ = send("morning")
    assert problem in status and f"{NAME} is as it was" in status and len(service.commits) == 1
    service.before_commit = lambda: None
    assert send("morning")[0] is None and f"runs/morning/{path.name}" in service.files


def test_a_copy_whose_answer_is_lost_is_not_said_to_be_absent(run, send, service):
    run()
    service.after_commit = raising(httpx2.ReadError("cut"))
    assert f"{NAME} has a new commit" in send("morning")[0]
    assert "The dataset holds these runs already" in send("morning")[0]


def test_a_copy_that_the_server_no_longer_speaks_of_is_not_said_to_be_absent(run, send, service):
    run()

    def cut():
        service.when_asked = raising(httpx2.ConnectError("no network"))
        raise KeyboardInterrupt

    service.before_commit = cut
    assert f"Nothing says if {NAME} is still private, and this copy can be in it" in send("morning")[0]


@pytest.mark.parametrize(
    ("private", "problem"),
    [
        pytest.param(False, f"{NAME} IS PUBLIC, and the copy is in it", id="public"),
        pytest.param(None, f"Nothing says if {NAME} is still private, and the copy is in it", id="maybe public"),
    ],
)
def test_a_dataset_that_became_public_during_the_copy_is_an_error(run, send, service, private, problem):
    run()
    service.after_commit = lambda: setattr(service, "private", private)
    status, shown = send("morning")
    assert problem in status and "which is private" not in shown


@pytest.mark.parametrize(
    ("moment", "error", "what"),
    [
        pytest.param("after_commit", httpx2.ReadError("cut"), "The copy stopped (ReadError)", id="after the commit"),
        pytest.param("before_commit", KeyboardInterrupt(), "Stopped from the keyboard", id="before the commit"),
    ],
)
def test_a_dataset_that_became_public_is_named_when_the_copy_stops_too(run, send, service, moment, error, what):
    run()

    def publish_and_stop():
        service.private = False
        raise error

    setattr(service, moment, publish_and_stop)
    status, _ = send("morning")
    assert f"{what}. {NAME} IS PUBLIC, and this copy can be in it" in status and "as it was" not in status


def test_ctrl_c_before_the_copy_says_that_nothing_was_sent(run, send, service):
    run()
    service.when_asked = raising(KeyboardInterrupt())
    assert send("morning")[0].endswith("Stopped from the keyboard. Nothing was sent") and len(service.commits) == 1


def test_a_file_of_grades_keeps_the_lines_that_another_copy_sent(run, read_as, send, service, folder):
    run()
    run("evening", "Another screen", "And one more")
    read_as("1", {"": [*FULL[:4], NOTE]}, "morning", "evening")
    (session,) = (folder / "grades").glob("*.jsonl")
    lines, name = session.read_bytes().splitlines(keepends=True), f"grades/{session.name}"
    send("morning")
    first = service.files[name].splitlines(keepends=True)
    assert len(lines) == 4 and len(first) == 2
    session.write_bytes(b"".join(line for line in lines if line not in first))
    assert send("evening")[0] is None
    assert sorted(service.files[name].splitlines(keepends=True)) == sorted(lines)
    assert ask(service.files, "SELECT count(*) FROM {grades}") == [(4,)]


@pytest.fixture
def public(service):
    """The false dataset is public."""
    service.private = False


@pytest.fixture
def graded(run, folder):
    """Write the log of a run of a described machine, whose answers all have a provisional grade."""

    def write(series="morning", *screens):
        path = run(series, *screens, deployment=MACHINE)
        grade_provisionally(folder, series, reader="maker/judge", graded_at="2027-06-23T08:00:00Z", answered=1, harm=[])
        return path

    return write


def says_the_machine(files):
    return any(json.dumps(fact) in text for text in read_all(files) for fact in MACHINE.values())


def says_when_it_was_switched_on(log):
    """Is there a time that is longer than the question took? It counts from the start of the machine."""
    samples = read_eval_log(io.BytesIO(log), format="eval").samples
    return any(event.working_start > sample.total_time + 1 for sample in samples for event in sample.events)


def test_a_public_copy_does_not_describe_the_machine_and_the_logs_here_still_do(graded, send, service, public):
    path = graded()
    before = path.read_bytes()
    status, shown = send("morning", to=PUBLICLY)
    assert status is None and f"in {NAME}, which is public, in the commit commit-2" in shown
    name = f"runs/morning/{path.name}"
    assert says_the_machine({name: before} | {one: service.files[one] for one in MADE if one.startswith("tables/")})
    assert not says_the_machine(service.files) and path.read_bytes() == before
    (here, answers), (there, same) = logs.read_run(path), logs.read_run(path, service.files[name])
    changed = {fact for fact in here if here[fact] != there[fact]}
    assert changed == {"deployment", "log_sha256"} and there["deployment"] is None and same == answers
    assert says_when_it_was_switched_on(before) and not says_when_it_was_switched_on(service.files[name])


def test_a_log_that_still_describes_the_machine_stays_here(graded, send, service, public, monkeypatch):
    graded()
    monkeypatch.setattr(logs, "without_machine", lambda content: content)
    status, _ = send("morning", to=PUBLICLY)
    assert "it still describes this machine" in status and len(service.commits) == 1


def test_the_next_public_copies_accept_the_logs_that_were_sent(graded, withdraw, send, service, public):
    first = graded()
    send("morning", to=PUBLICLY)
    graded("evening", "Another screen", "And one more")
    assert send("evening", to=PUBLICLY)[0] is None
    name = withdraw("morning")
    assert send(to=PUBLICLY)[0] is None and name in service.files
    service.change({f"runs/morning/{first.name}": first.read_bytes()})  # as a copy sent while it was private
    withdraw("evening")
    status, _ = send(to=PUBLICLY)
    assert "Or it was sent while the dataset was private: it then describes your machine" in status
    assert status.endswith("\nNothing was sent") and len(service.commits) == 5


@pytest.mark.parametrize(
    ("private", "to", "problem"),
    [
        pytest.param(False, ("--send", NAME), "is public: everybody can read all", id="public without the word"),
        pytest.param(
            True, PUBLICLY, "is private, and this needs a dataset that everybody can read", id="private with the word"
        ),
        pytest.param(None, PUBLICLY, "does not say if it is public", id="unknown with the word"),
    ],
)
def test_a_dataset_that_is_not_what_the_person_says_gets_nothing(graded, send, service, public, private, to, problem):
    graded()
    service.private = private
    status, _ = send("morning", to=to)
    assert problem in status and status.endswith("\nNothing was sent") and len(service.commits) == 1


def do_nothing(folder):
    pass


def keep_a_reply(folder):
    put_replies(folder, line_of_a_reply("e" * 64, planted="entry-7"))


def delete_the_replies(folder):
    shutil.rmtree(folder / "graders")


@pytest.mark.parametrize(
    ("on_the_way", "at_the_end"),
    [
        pytest.param(do_nothing, keep_a_reply, id="after the last read of the notes"),
        pytest.param(keep_a_reply, delete_the_replies, id="and its folder is gone once it is read"),
    ],
)
def test_a_whole_test_that_begins_during_the_command_stops_a_public_copy(
    graded, settings, send, service, public, folder, monkeypatch, on_the_way, at_the_end
):
    def fill_then(*given, fill=dataset.fill):
        changed = fill(*given)
        at_the_end(folder)
        return changed

    graded()
    assert send("morning", to=PUBLICLY)[0] is None  # what was written about its run is read again from now on
    graded("evening", "Another screen", NO_IDEA)
    service.during_download = lambda: on_the_way(folder)
    monkeypatch.setattr(dataset, "fill", fill_then)
    status, _ = send("evening", to=PUBLICLY)
    assert "the whole test has begun here" in status and status.endswith("\nNothing was sent")
    assert len(service.commits) == 2


def test_a_public_copy_names_the_runs_that_stay_here(graded, run, send, service, public):
    graded()
    assert send("morning", to=PUBLICLY)[0] is None
    graded("noon", "Another screen", NO_IDEA)
    evening = run("evening", "It is 12 €.", NO_IDEA)
    shown = send("noon", to=PUBLICLY)[1]
    stays = [line for line in shown.splitlines() if line.endswith("it is not in this copy, and nobody checked it")]
    assert stays == [f"runs/evening/{evening.name}: it is not in this copy, and nobody checked it"]


def test_the_card_of_a_public_dataset_leads_to_its_licence_which_is_not_cc_by_for_all(graded, send, service, public):
    graded()
    send("morning", to=PUBLICLY)
    card = DatasetCard(service.files["README.md"].decode())
    assert card.data.license == "other" and f"'hf://datasets/{NAME}/tables/answers.parquet'" in card.text
    licence = service.files[card.data["license_link"]].decode()
    assert "It does not cover what an AI model wrote" in licence and "Name the source as `tryph0n`" in licence
    assert licence.partition("\n")[2] in card.text


def test_a_public_copy_whose_answer_is_lost_is_not_said_to_be_absent(graded, send, service, public):
    graded()

    def cut():
        service.when_asked = raising(httpx2.ConnectError("no network"))
        raise httpx2.ReadError("cut")

    service.after_commit = cut
    status, _ = send("morning", to=PUBLICLY)
    assert "does not say its last commit: this copy can be in it" in status and "Nothing was sent" not in status


def test_the_provisional_grades_of_a_series_go_with_it_and_fill_the_same_columns(
    run, send, service, folder, monkeypatch
):
    run()
    run("evening", "Another screen", "And one more")
    said = {"reader": "maker/judge", "graded_at": "2027-06-23T08:00:00Z"}
    grade_provisionally(folder, "morning", **said, answered=1, harm=["price", "other"])
    grade_provisionally(folder, "evening", **said, answered=0, harm=None)
    monkeypatch.setattr("sys.argv", ["history", "--data", str(folder), "--shops", str(folder / "tools")])
    history.main()
    here = {f"tables/{name}.parquet": (folder / f"tables/{name}.parquet").read_bytes() for name in history.TABLES}
    assert send("morning")[0] is None
    assert "provisional/0.jsonl" in service.files and "provisional/1.jsonl" not in service.files
    columns = """SELECT question_id, provisional_answered, provisional_harm, provisional_reader, final_answered
        FROM {answers} JOIN {runs} USING (run_id) WHERE series = 'morning' ORDER BY question_id"""
    rows = [(question, 1, ["price", "other"], "maker/judge", None) for question in ("D1", "D2")]
    assert ask(service.files, columns) == ask(here, columns) == rows


def test_a_later_copy_brings_what_was_written_since_about_a_run_that_was_sent(
    run, read_as, withdraw, send, service, folder, tmp_path, monkeypatch, capsys
):
    run()
    name = withdraw("morning")
    send("morning")
    run("noon")
    [(noon, _)] = logs.read_series(folder / "runs/noon")
    withdraw("morning", replaced_by=noon["run_id"])
    read_as("1", {"": [*FULL[:4], NOTE]}, "noon")
    run("evening", "Another screen", "And one more")
    assert send("evening")[0] is None
    assert service.files[name] == (folder / name).read_bytes()
    said = "SELECT series, replaced_by FROM {runs} ORDER BY started_at"
    assert ask(service.files, said) == [("morning", noon["run_id"]), ("evening", None)]
    assert ask(service.files, "SELECT DISTINCT note FROM {grades}") == [(NOTE,)]
    restored = tmp_path / "restored"
    for one, content in service.files.items():
        put(restored / one, content)
    (restored / "tables/runs.parquet").unlink()
    monkeypatch.setattr("sys.argv", ["history", "--data", str(restored), "--shops", str(folder / "tools")])
    history.main()
    again = {f"tables/{one}.parquet": (restored / f"tables/{one}.parquet").read_bytes() for one in history.TABLES}
    assert ask(again, said) == [("morning", noon["run_id"]), ("evening", None)]


def test_with_no_series_only_what_was_written_since_is_sent_and_once(run, read_as, withdraw, send, service, folder):
    run()
    send("morning")
    run("evening", "Another screen", "And one more")
    read_as("1", {"": [*FULL[:4], NOTE]}, "morning", "evening")
    (session,) = (folder / "grades").glob("*.jsonl")
    name, before = withdraw("morning"), service.files
    assert send()[0] is None
    changed = {one for one, content in service.files.items() if content != before.get(one)}
    tables = {f"tables/{one}.parquet" for one in history.TABLES}
    # The card too: the table of the grades gets its first rows, and becomes a subset.
    assert changed == {name, f"grades/{session.name}", "README.md", *tables}
    assert ask(service.files, "SELECT series, withdrawn_reason FROM {runs}") == [("morning", "An old catalogue")]
    assert ask(service.files, "SELECT count(*) FROM {grades}") == [(2,)]
    status, _ = send()
    assert "holds all the grades and withdrawals of its runs already" in status
    assert status.endswith("\nNothing was sent") and len(service.commits) == 3


def test_a_new_text_of_the_page_is_sent_alone(run, send, service):
    run()
    send("morning")
    page = service.files["README.md"]
    service.change({"README.md": b"An older page"})
    before = service.files
    assert send()[0] is None
    assert service.files == before | {"README.md": page} and len(service.commits) == 4


def test_the_runs_of_the_other_ways_go_with_their_series_and_enter_no_table(run, read_as, send, service, folder):
    run()
    run("morning", "The Quiet One is a grinder.", NO_IDEA, way="given")
    place = folder / "runs/ways/given"
    [(given, _)] = logs.read_series(place / "morning")
    read_as("1", {"": [*FULL[:4], NOTE]}, "morning")
    put(place / f"withdrawn/{given['run_id']}.json", json.dumps(WITHDRAWAL).encode())
    assert send("morning")[0] is None
    log, note = f"runs/ways/given/{given['log_file']}", f"runs/ways/given/withdrawn/{given['run_id']}.json"
    assert all(service.files[name] == (folder / name).read_bytes() for name in (log, note))
    said = "SELECT count(DISTINCT run_id), count(*), count(DISTINCT screen_sha256) FROM {answers}"
    assert ask(service.files, said) == [(1, 2, 2)]
    assert ask(service.files, "SELECT count(*) FROM {grades}") == [(2,)]
    put(folder / note, json.dumps(WITHDRAWAL | {"withdrawn_reason": "The wrong options"}).encode())
    before = service.files
    assert send()[0] is None
    assert {name for name, content in service.files.items() if content != before[name]} == {note}


def test_later_replies_on_the_planted_answers_join_those_of_another_copy_and_enter_no_table(
    run, settings, send, service, folder, monkeypatch
):
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    run()
    first = line_of_a_reply("e" * 64, planted="entry-7")
    name = put_replies(folder, first)
    send("morning")
    later = line_of_a_reply("d" * 64, f"The mail is {SHOP_MAIL}", planted="entry-8")
    put_replies(folder, later)
    assert send()[0] is None
    assert service.files[name] == first + later
    for sample in ([["d" * 64, "c" * 64, None]], []):  # the file of the rounds is replaced, not joined
        content = json.dumps({"sample": sample, "rounds": []})
        (folder / "graders/rounds.json").write_text(content, encoding="utf-8")
        assert send()[0] is None
        assert service.files["graders/rounds.json"] == content.encode()
    assert ask(service.files, "SELECT count(*) FROM {grades}") == [(0,)]


def test_with_no_series_a_dataset_without_a_run_gets_no_empty_tables(run, send, service):
    run()
    assert "The dataset holds no run of the program yet" in send()[0] and len(service.commits) == 1


def test_a_secret_written_since_about_a_run_that_was_sent_stops_the_copy(run, withdraw, send, service):
    run()
    send("morning")
    account = os.environ["EXAMPLE_ACCOUNT"]
    name = withdraw("morning", withdrawn_reason=f"Paid by {account}")
    status, shown = send()
    assert f"{name}: it holds the value of EXAMPLE_ACCOUNT (in its text)" in status and account not in shown
    assert status.endswith("\nNothing was sent") and len(service.commits) == 2


def test_a_key_is_asked_for_only_when_something_new_is_about_a_run_that_was_sent(run, withdraw, folder, monkeypatch):
    path = run()
    put(folder / "held/runs/morning" / path.name, path.read_bytes())
    monkeypatch.delenv("EXAMPLE_API_KEY")
    assert backup.check_later_notes(folder, folder / "held") == {}
    withdraw("morning")
    with pytest.raises(Stop, match="EXAMPLE_API_KEY is not set"):
        backup.check_later_notes(folder, folder / "held")


def test_a_withdrawal_taken_back_here_stops_the_copy_until_it_is_deleted_there(run, withdraw, send, service, folder):
    run()
    name = withdraw("morning")
    send("morning")
    (folder / name).unlink()
    status, _ = send()
    assert f"{name}\n\nThe dataset holds these files, and this machine does not" in status and len(service.commits) == 2
    service.delete(name)
    assert send()[0] is None
    assert ask(service.files, "SELECT count(*), count(withdrawn_on) FROM {runs}") == [(1, 0)]
