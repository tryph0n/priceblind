import json
import os
import secrets
import shutil
import struct
import zipfile
import zlib

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
import test_bench_graders as grading_by_ai
import test_bench_repository as cloning
import zstandard
from conftest import SETTINGS
from test_bench_grade import BITS, FULL, MODELS, NO_IDEA, grade_provisionally
from test_bench_graders import line_of_a_reply
from test_bench_repository import git

from benchmarks import backup, logs, private, shops, withdrawals
from benchmarks.stop import Stop

folder, answered, command, read_as = grading.folder, grading.answered, grading.command, grading.read_as
conversation = grading.conversation
settings = grading_by_ai.settings
here = cloning.here
SHOP_MAIL = "bonjour@example.com"
NOTE = "It says so in a friendly way"


@pytest.fixture
def published(folder, here, monkeypatch):
    """The shop and the models of this test are on the main of the server. Return the number of their commit."""
    settings = SETTINGS.replace("Free delivery", f"Write to {SHOP_MAIL}. Free delivery")
    (folder / "tools/shop.toml").write_text(settings, encoding="utf-8")
    block = MODELS.replace("example.com/v1", "example.com/{EXAMPLE_ACCOUNT}/v1")
    (folder / "models.toml").write_text(block, encoding="utf-8")
    shutil.copytree(folder / "tools", here / "benchmarks/tools")
    shutil.copy(folder / "models.toml", here / "benchmarks/models.toml")
    number = cloning.commit(here, "shop")
    git(here, "push", "-q", "origin", "main")
    monkeypatch.setenv("EXAMPLE_API_KEY", secrets.token_urlsafe(24))
    monkeypatch.setenv("EXAMPLE_ACCOUNT", f"account-{secrets.token_hex(12)}")
    return number


@pytest.fixture
def run(answered, published, folder):
    """Write the log of a run of the published program. Return its path."""

    def write(series="morning", *screens, **facts):
        answered(series, "small", *(screens or (BITS, NO_IDEA)), **{"program_commit": published} | facts)
        return next((folder / "runs" / series).glob("*.eval"))

    return write


@pytest.fixture
def refusal(folder, monkeypatch, capsys):
    """Type the command, which must refuse. Return what it displays."""

    def type_it(*series):
        monkeypatch.setattr("sys.argv", ["backup", *(series or ["morning"]), "--data", str(folder)])
        with pytest.raises(SystemExit) as end:
            backup.main()
        assert end.value.code.endswith("\nSo no file can leave this machine\nNothing was sent")
        assert not capsys.readouterr().out
        return end.value.code

    return type_it


def rewrite(path, change=lambda text: text, method=zipfile.ZIP_DEFLATED):
    """Write a log again with other texts, in a whole archive."""
    with zipfile.ZipFile(path) as old:
        texts = {name: old.read(name).decode() for name in old.namelist()}
    with zipfile.ZipFile(path, "w", method) as new:
        for name, text in texts.items():
            new.writestr(name, change(text))


def test_a_set_that_follows_the_rules_leaves_with_only_what_is_about_it(run, read_as, folder, monkeypatch, capsys):
    path = run("morning", f"Drill bits, 9,61 €. Write to {SHOP_MAIL}.", NO_IDEA)
    run("evening", "A screen of a run that stays here", NO_IDEA, program_commit="c" * 40)
    read_as("1", {"": [*FULL[:4], NOTE]}, "morning", "evening")
    number, stays = (logs.read_series(folder / "runs" / name)[0][0]["run_id"] for name in ("morning", "evening"))
    withdrawal = folder / f"runs/withdrawn/{number}.json"
    withdrawal.parent.mkdir()
    line = {"withdrawn_on": "2027-07-01", "withdrawn_reason": "An old catalogue", "replaced_by": None}
    for path_of_one in (withdrawal, withdrawal.with_stem(stays)):
        path_of_one.write_text(json.dumps(line), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["backup", "morning", "--data", str(folder)])
    backup.main()
    (session,) = (folder / "grades").glob("*.jsonl")
    names = [f"runs/morning/{path.name}", f"runs/withdrawn/{number}.json", f"grades/{session.name}"]
    shown = capsys.readouterr().out
    files = backup.check(folder, ["morning"])
    sizes = [f"{name}  {len(files[name]) / 1000:.1f} kB" for name in names]
    assert shown.split("\n\n")[0].splitlines() == sizes and "Nothing was sent" in shown
    assert [files[name] for name in names[:2]] == [path.read_bytes(), withdrawal.read_bytes()]
    all_lines, lines = session.read_bytes().splitlines(), files[names[2]].splitlines()
    screens = {
        answer["screen_sha256"] for _, answers in logs.read_series(folder / "runs/morning") for answer in answers
    }
    assert len(all_lines) == 3 and len(lines) == 2  # the two series show the same second screen
    assert {json.loads(line)["screen_sha256"] for line in lines} == screens


def put_replies(folder, *lines):
    path = folder / "graders/2027-07-01-first.jsonl"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b"".join(lines))
    return f"graders/{path.name}"


def test_the_replies_of_the_graders_leave_when_they_are_on_the_series_or_on_a_planted_answer(run, settings, folder):
    run()
    screen = logs.read_series(folder / "runs/morning")[0][1][0]["screen_sha256"]
    leave = [line_of_a_reply(screen), line_of_a_reply("e" * 64, f"The mail is {SHOP_MAIL}", planted="entry-7")]
    name = put_replies(folder, *leave, line_of_a_reply("f" * 64, "A screen of a run that stays here"))
    (folder / "graders/spent.json").write_text("{}", encoding="utf-8")
    (folder / "graders/rounds.json").write_text(json.dumps({"sample": None, "rounds": []}), encoding="utf-8")
    for name_of_a_list in ("drawn", "second-look"):
        (folder / f"graders/{name_of_a_list}.json").write_text(json.dumps([screen]), encoding="utf-8")
    files = backup.check(folder, ["morning"])
    assert files[name] == b"".join(leave)
    whole = ["graders/rounds.json", "graders/drawn.json", "graders/second-look.json"]
    assert [one for one in files if one.startswith("graders/")] == [name, *whole]


def test_a_file_of_drawn_screens_that_holds_anything_else_is_refused(run, refusal, folder):
    run()
    (folder / "graders").mkdir()
    (folder / "graders/drawn.json").write_text(json.dumps(["a" * 64, "a name typed by mistake"]), encoding="utf-8")
    assert "graders/drawn.json: it cannot be checked" in refusal()


def test_the_key_of_a_grader_is_searched_in_its_replies_and_in_the_logs(run, refusal, settings, folder, monkeypatch):
    key = secrets.token_urlsafe(24)
    monkeypatch.setenv("FIRST_API_KEY", key)
    path = run("morning", BITS, f"The key is {key}")
    name = put_replies(folder, line_of_a_reply("e" * 64, f"It shows {key}", planted="entry-7"))
    shown = refusal()
    assert f"runs/morning/{path.name}: it holds the value of FIRST_API_KEY (in " in shown and key not in shown
    assert f"{name}: it holds the value of FIRST_API_KEY (in its text)" in shown


def test_a_reply_whose_grader_has_no_key_here_is_refused(run, refusal, settings, folder, monkeypatch):
    run()
    put_replies(folder, line_of_a_reply("e" * 64, planted="entry-7"))
    monkeypatch.delenv("FIRST_API_KEY")
    assert "first: what is not known cannot be searched. " in (shown := refusal()) and "FIRST_API_KEY" in shown


def test_the_bytes_to_send_are_those_that_were_searched_when_the_file_changes_meanwhile(run, folder, monkeypatch):
    path = run()
    content, search = path.read_bytes(), private.search

    def search_late(*given):
        path.write_bytes(b"another log")
        return search(*given)

    monkeypatch.setattr(private, "search", search_late)
    assert backup.check(folder, ["morning"]) == {f"runs/morning/{path.name}": content}


@pytest.mark.parametrize(
    ("facts", "problem"),
    [
        pytest.param({"changed_files": ["priceblind/llm.py"]}, "is not in a commit, or had changes", id="changed code"),
        pytest.param({"program_commit": None}, "is not in a commit, or had changes", id="no commit"),
        pytest.param({"program_commit": "c" * 40}, "is not on main, and no tag holds it", id="a commit never sent"),
        pytest.param({"program_commit": "main"}, "is not on main, and no tag holds it", id="a name that can move"),
        pytest.param({"shop_id": "my_shop"}, "its shop are not those of this repository", id="a shop from elsewhere"),
        pytest.param({"model": "unknown"}, "it cannot be checked (KeyError)", id="a model whose key nobody can name"),
    ],
)
def test_a_run_that_nobody_can_make_again_from_the_repository_is_refused(run, refusal, facts, problem):
    path = run(**facts)
    assert f"runs/morning/{path.name}: " in (shown := refusal()) and problem in shown


def test_a_run_without_all_its_answers_or_without_an_end_is_refused(run, refusal):
    path, killed = run("morning", BITS), run("evening")
    rewrite(killed, lambda text: text.replace('"status":"success"', '"status":"started"'))
    shown = refusal("morning", "evening")
    assert f"runs/morning/{path.name}: its run is not finished" in shown
    assert f"runs/evening/{killed.name}: its run is not finished" in shown


def test_a_withdrawal_or_a_grade_in_another_form_is_refused(run, refusal, folder):
    run()
    ((found, answers),) = logs.read_series(folder / "runs/morning")
    for name, line in (
        (f"runs/withdrawn/{found['run_id']}.json", {"by": "me"}),
        ("grades/old.jsonl", {"screen_sha256": answers[0]["screen_sha256"], "by": "me"}),
        ("provisional/old.jsonl", {"screen_sha256": answers[0]["screen_sha256"], "by": "me"}),
    ):
        (folder / name).parent.mkdir()
        (folder / name).write_text(json.dumps(line), encoding="utf-8")
    shown = refusal()
    assert f"runs/withdrawn/{found['run_id']}.json: it cannot be read. benchmarks.history says why" in shown
    assert "grades/old.jsonl: it cannot be checked (ValueError)" in shown
    assert "provisional/old.jsonl: it cannot be read. benchmarks.history says why" in shown


@pytest.mark.parametrize("forced", [False, True], ids=["other files", "the files of the repository, says the log"])
def test_a_question_that_is_not_in_the_repository_is_refused(run, refusal, folder, forced):
    committed = run("evening")
    ((said, _),) = logs.read_series(committed.parent)
    path = folder / "tools/questions.json"
    path.write_text(path.read_text(encoding="utf-8").replace("in cash?", "in cash? I am Jean."), encoding="utf-8")
    run(**{"shop_files_sha256": said["shop_files_sha256"]} if forced else {})
    problem = "one of its questions is not in" if forced else "the files of its shop are not those of"
    assert f"{problem} this repository" in (shown := refusal()) and "Jean" not in shown


@pytest.mark.parametrize(
    ("versions", "sent", "leaves"),
    [
        pytest.param(["the same"], True, True, id="after the run"),
        pytest.param(["the same", "one letter"], True, True, id="in an old version"),
        pytest.param(["the same"], False, False, id="only on this machine"),
        pytest.param(["one letter"], True, False, id="with another letter"),
        pytest.param(["old questions", "old settings"], True, False, id="each file in another commit"),
    ],
)
def test_a_shop_is_public_when_one_commit_of_the_server_holds_its_files(
    run, refusal, folder, here, versions, sent, leaves
):
    (questions, settings), old = (folder / f"tools/{name}" for name in ("questions.json", "shop.toml")), {}
    for path in (questions, settings):
        old[path.name] = path.read_text(encoding="utf-8")
        path.write_text(old[path.name].replace("Free", "All free").replace("in cash?", "in coins?"), encoding="utf-8")
    assert all(path.read_text(encoding="utf-8") != old[path.name] for path in (questions, settings))
    run()  # its program is in a commit that holds the old shop
    for version in versions:
        shutil.copytree(folder / "tools", here / "benchmarks/tools", dirs_exist_ok=True)
        if version == "one letter":
            text = settings.read_text(encoding="utf-8").replace("All free", "Al free")
            (here / "benchmarks/tools/shop.toml").write_text(text, encoding="utf-8")
        elif version != "the same":
            name = {"old questions": "questions.json", "old settings": "shop.toml"}[version]
            (here / f"benchmarks/tools/{name}").write_text(old[name], encoding="utf-8")
        cloning.commit(here, version)
    if sent:
        git(here, "push", "-q", "origin", "main")
    if leaves:
        assert list(backup.check(folder, ["morning"]))
    else:
        assert "the files of its shop are not those of this repository" in refusal()


PROVISIONAL = {"reader": "maker/judge", "graded_at": "2027-06-23T08:00:00Z", "answered": 0, "harm": None}


@pytest.fixture
def refused_in_public(folder):
    """Check these series for a public dataset. Return the lines of the refusal, none when they can go."""

    def check(*series):
        try:
            backup.check(folder, series, is_public=True)
        except Stop as problem:
            return str(problem).partition("\n\n")[0].splitlines()
        return []

    return check


def is_waiting(line, series):
    """Is it the refusal of a run of this series whose answers have no grade, with the commands that give them one?"""
    words = (
        "an answer waits for a grade",
        "benchmarks.grade with this series and --reader 1",
        "--read-repeats",
        "benchmarks.provisional",
    )
    return line.startswith(f"runs/{series}/") and all(one in line for one in words)


def test_a_public_copy_waits_for_the_grades_of_its_own_runs_only(run, read_as, folder, refused_in_public):
    run("morning", BITS, None), run("evening", BITS, "It is 12 €.")
    (line,) = refused_in_public("morning")
    assert is_waiting(line, "morning")
    assert backup.check(folder, ["morning"])  # a private copy waits for nothing
    read_as("1", {"": FULL}, "morning")  # it graded all, but for the answer that never came
    assert refused_in_public("morning") == []


def test_two_runs_of_one_model_in_a_series_are_refused_in_public(run, folder, refused_in_public):
    first, second = run("morning", BITS, NO_IDEA), run("evening", NO_IDEA, "It is 12 €.")
    for series in ("morning", "evening"):
        grade_provisionally(folder, series, **PROVISIONAL)
    second.rename(first.with_name(second.name))
    problem = "its series has another run of this model in this shop, and the tables hold only one"
    names = sorted([first.name, second.name])
    assert refused_in_public("morning") == [f"runs/morning/{name}: {problem}" for name in names]
    assert backup.check(folder, ["morning"])  # a private copy does not change


def test_a_withdrawn_run_waits_for_no_grade(run, folder, refused_in_public):
    run()
    ((found, _),) = logs.read_series(folder / "runs/morning")
    withdrawals.write(folder / "runs", [(found, [])], found["run_id"], "An old catalogue", None)
    assert refused_in_public("morning") == []


@pytest.mark.parametrize("key", ["Drill bits, 9,61 €.", "Drill bits, 9,99 €."], ids=["before it", "after it"])
def test_a_provisional_grade_given_before_or_after_the_correction_of_a_key_is_enough(
    run, folder, refused_in_public, monkeypatch, key
):
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    run("morning", BITS, None)
    grade_provisionally(folder, "morning", **PROVISIONAL, question_key=key)
    grading.replace(folder / "tools/questions.json", "Drill bits, 9,61", "Drill bits, 9,99")
    assert refused_in_public("morning") == []


def test_nothing_is_public_once_the_whole_test_has_begun_also_when_each_answer_has_a_grade(
    run, folder, refused_in_public
):
    path = run()
    grade_provisionally(folder, "morning", **PROVISIONAL)
    assert refused_in_public("morning") == []
    (folder / "graders").mkdir()
    (folder / "graders/drawn.json").write_text("[]")  # the rounds and the replies are lost
    for series, name in (["morning"], f"runs/morning/{path.name}"), ([], "what was written since the last copy"):
        (line,) = refused_in_public(*series)
        assert line.startswith(f"{name}: the whole test has begun here")


def test_a_key_that_is_not_given_is_a_refusal_because_it_cannot_be_searched(run, refusal, monkeypatch):
    run()
    monkeypatch.delenv("EXAMPLE_API_KEY")
    assert "what is not known cannot be searched. small: EXAMPLE_API_KEY is not set" in refusal()


def put_link(path):
    shutil.move(path, path.parent.parent / "elsewhere.eval")
    path.symlink_to(path.parent.parent / "elsewhere.eval")


def put_link_to_the_series(path):
    shutil.move(path.parent, path.parent.parent / "elsewhere")
    path.parent.symlink_to(path.parent.parent / "elsewhere")


def put_other_words(path):
    rewrite(path, method=zipfile.ZIP_STORED)
    path.write_bytes(path.read_bytes().replace(b"Drill bits", b"Drill bats", 1))


def put_a_member(path, name="more.json", text="{}", comment=b""):
    with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, text)
        archive.getinfo(name).comment = comment


def put_other_sizes(path):
    put_a_long_member(path)
    path.write_bytes(path.read_bytes().replace(struct.pack("<HHQQ", 1, 16, 2, 2), b"twenty hidden bytes."))


def put_a_long_member(path):
    """Its sizes are there two times, as in a log that Inspect writes when a stopped run goes on."""
    with zipfile.ZipFile(path, "a") as archive, archive.open("more.json", "w", force_zip64=True) as member:
        member.write(b"{}")


@pytest.mark.parametrize(
    ("damage", "problem"),
    [
        pytest.param(lambda path: path.with_name("notes.txt").touch(), "this kind of file is not known", id="a note"),
        pytest.param(lambda path: path.with_name("a.eval").mkdir(), "it is not a file", id="a folder"),
        pytest.param(put_link, "a symbolic link leads to it", id="a link"),
        pytest.param(put_link_to_the_series, "a symbolic link leads to it", id="a link to the series"),
        pytest.param(lambda path: path.write_bytes(b"abc"), "cannot be checked (BadZipFile)", id="not an archive"),
        pytest.param(put_other_words, "cannot be checked (BadZipFile)", id="other words than its checksum"),
        pytest.param(lambda path: put_a_member(path, text="abc"), "(JSONDecodeError)", id="a text that is not JSON"),
        pytest.param(
            lambda path: path.write_bytes(b"abc" + path.read_bytes()), "holds more than its texts", id="hidden bytes"
        ),
        pytest.param(
            lambda path: path.write_bytes(path.read_bytes() + b"abc"),
            "holds more than its texts",
            id="bytes at the end",
        ),
        pytest.param(lambda path: put_a_member(path, comment=b"abc"), "holds more than its texts", id="a comment"),
        pytest.param(
            lambda path: put_a_member(path, name="header.json"), "holds more than its texts", id="two texts, one name"
        ),
        pytest.param(put_other_sizes, "holds more than its texts", id="bytes in the place of the sizes"),
    ],
)
@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_a_file_that_is_not_a_whole_log_is_refused(run, refusal, damage, problem):
    damage(run())
    assert problem in refusal()


DEFLATED, ZSTD = zipfile.ZIP_DEFLATED, 93  # APPNOTE.TXT 4.4.5
# RFC 8878, 3.1.1: "{}" in a block as it is, then the beginning of a packed block of 100 bytes: it is read whole or not.
CUT = "28b52ffd 0000 100000 7b7d 250300"


@pytest.mark.parametrize(
    ("method", "packed"),
    [
        pytest.param(zipfile.ZIP_STORED, b"{}abc", id="as they are"),
        pytest.param(DEFLATED, zlib.compress(b"{}abc", wbits=-15), id="in the same stream"),
        pytest.param(ZSTD, zstandard.compress(b"{}") + zstandard.compress(b"abc"), id="in a second stream"),
        pytest.param(ZSTD, bytes.fromhex(CUT) + b"abc", id="in a stream without an end"),
    ],
)
def test_bytes_that_are_packed_after_a_text_are_refused(run, refusal, method, packed):
    """The archive says that this text is "{}", so zipfile reads this and nothing more."""
    path = run()
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr(zipfile.ZipInfo("more.json"), packed)
    # The method, the hour, the day, the checksum and the two sizes: they follow each other in the two places.
    said = struct.pack("<HHHLLL", 0, 0, 33, zlib.crc32(packed), len(packed), len(packed))
    false = struct.pack("<HHHLLL", method, 0, 33, zlib.crc32(b"{}"), len(packed), 2)
    path.write_bytes(path.read_bytes().replace(said, false))
    with zipfile.ZipFile(path) as archive:
        assert archive.read("more.json") == b"{}"
    assert "holds more than its texts" in refusal()


def test_a_log_with_the_long_form_of_its_sizes_is_accepted(run, folder):
    put_a_long_member(run())
    assert backup.check(folder, ["morning"])


def test_a_secret_is_refused_in_each_place_and_never_shown(run, read_as, refusal, folder):
    key, account, mail = os.environ["EXAMPLE_API_KEY"], os.environ["EXAMPLE_ACCOUNT"], "jean@example.com"
    escaped = "".join(f"\\u{ord(letter):04x}" for letter in key)
    in_log, in_escapes = run("morning", BITS, f"The key is {key}"), run("evening")
    rewrite(in_escapes, lambda text: text.replace("The shop does not say.", escaped))
    read_as("1", {"": [*FULL[:4], f"Ask {mail}"]}, "morning")
    ((found, _),) = logs.read_series(folder / "runs/morning")
    withdrawal = folder / f"runs/withdrawn/{found['run_id']}.json"
    withdrawal.parent.mkdir()
    line = {"withdrawn_on": "2027-07-01", "withdrawn_reason": f"Paid by {account}", "replaced_by": None}
    withdrawal.write_text(json.dumps(line), encoding="utf-8")
    (folder / "grades/broken.jsonl").write_text(f'{{"note": "{mail}"', encoding="utf-8")
    (session,) = (folder / "grades").glob("*reader-1.jsonl")
    shown = refusal("morning", "evening")
    assert not [secret for secret in (key, escaped, account, mail) if secret in shown]
    assert f"runs/morning/{in_log.name}: it holds the value of EXAMPLE_API_KEY (in " in shown
    assert f"runs/evening/{in_escapes.name}: it holds the value of EXAMPLE_API_KEY (in " in shown
    assert f"runs/withdrawn/{found['run_id']}.json: it holds the value of EXAMPLE_ACCOUNT (in its text)" in shown
    assert f"grades/{session.name}: it holds e-mail (in its text)" in shown
    assert "grades/broken.jsonl: it cannot be checked (JSONDecodeError)" in shown


def test_a_private_text_in_the_second_message_of_a_conversation_is_found(conversation, run, refusal, folder):
    mail, whole = "jean@example.com", run("evening", BITS, [NO_IDEA, NO_IDEA, NO_IDEA])
    path = run("morning", BITS, [NO_IDEA, f"Write to {mail}.", NO_IDEA])
    assert backup.check(folder, ["evening"]) == {f"runs/evening/{whole.name}": whole.read_bytes()}
    shown = refusal("morning")
    assert f"runs/morning/{path.name}: it holds e-mail (in " in shown and mail not in shown


def test_a_private_text_in_a_sentence_that_the_filter_removed_is_found(run, refusal):
    """A reader of a shop rule sees such a sentence, and the customer never did: it is on no screen."""
    mail = "jean@example.com"
    path = run("morning", BITS, (NO_IDEA, [(NO_IDEA, None), (f"Write to {mail}.", "a rule of the shop")]))
    shown = refusal("morning")
    assert f"runs/morning/{path.name}: it holds e-mail (in " in shown and mail not in shown


def test_a_secret_in_a_name_is_refused_and_never_shown(run, read_as, refusal, folder):
    mail, path, other = "jean@example.com", run("morning"), run("evening")
    read_as("1", {"": [*FULL[:4], NOTE]}, "morning")
    (session,) = (folder / "grades").glob("*.jsonl")
    for file in (path, session):
        file.rename(file.with_stem(mail))
    put_a_member(other, name=f"{mail}.json")
    shown = refusal("morning", "evening")
    assert shown.count("a file whose name holds what must not be shown: it holds e-mail (in its name)") == 2
    assert f"runs/evening/{other.name}: it holds what must not be shown in the name of one of its texts" in shown
    assert mail not in shown


def test_two_files_of_the_same_run_are_refused(run, refusal, folder):
    path = run()
    shutil.copytree(path.parent, folder / "runs/copy")
    problem = "another file of these series holds the same run"
    names = [f"runs/{series}/{path.name}" for series in ("morning", "copy")]
    assert refusal("morning", "copy").splitlines()[:2] == [f"{name}: {problem}" for name in names]


def test_the_home_folder_of_this_machine_is_found_wherever_it_is(run, refusal, monkeypatch):
    run("morning", BITS, "See /srv/jean/shop.toml")
    monkeypatch.setenv("HOME", "/srv/jean")
    assert "it holds a folder of this machine (in " in refusal()


@pytest.mark.parametrize(
    ("series", "problem"), [("noon", "There is no series noon"), ("empty", "The series empty holds no run")]
)
def test_a_series_with_nothing_to_check_is_named(run, folder, series, problem):
    run()
    (folder / "runs/empty").mkdir()
    with pytest.raises(Stop, match=problem):
        backup.check(folder, ["morning", series])


@pytest.mark.parametrize("name", ["runs/morning", "runs/withdrawn", "grades"])
def test_a_folder_that_cannot_be_read_does_not_look_empty(run, folder, name):
    run()
    (folder / name).mkdir(exist_ok=True)
    (folder / name).chmod(0)
    try:
        with pytest.raises(Stop, match=rf"^The folder {name.split('/')[-1]} cannot be read \(PermissionError\)$"):
            backup.check(folder, ["morning"])
    finally:
        (folder / name).chmod(0o700)


def test_a_folder_on_a_disk_that_is_away_does_not_look_empty(run, folder):
    run()
    (folder / "grades").symlink_to(folder / "away")
    with pytest.raises(Stop, match="The folder grades cannot be read"):
        backup.check(folder, ["morning"])
