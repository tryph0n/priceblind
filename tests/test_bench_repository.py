import subprocess

import pytest

from benchmarks import repository
from benchmarks.stop import Stop


def git(folder, *words):
    who = ["-c", "user.name=a", "-c", "user.email=a@example.com"]
    return subprocess.run(["git", "-C", folder, *who, *words], check=True, capture_output=True, text=True).stdout


def commit(folder, name):
    (folder / name).write_text(name, encoding="utf-8")
    git(folder, "add", ".")
    git(folder, "commit", "-q", "-m", name)
    return git(folder, "rev-parse", "HEAD").strip()


@pytest.fixture
def here(tmp_path, monkeypatch):
    """A clone of a server that is a folder of this test, with one commit on `main`."""
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "server")
    git(tmp_path, "init", "-q", "-b", "main", "here")
    folder = tmp_path / "here"
    git(folder, "remote", "add", "origin", tmp_path / "server")
    commit(folder, "first")
    git(folder, "push", "-q", "origin", "main")
    monkeypatch.setattr(repository, "FOLDER", folder)
    return folder


def test_a_commit_of_main_and_one_that_only_a_tag_holds_are_kept_by_the_server(here):
    first = git(here, "rev-parse", "HEAD").strip()
    git(here, "checkout", "-q", "-b", "work")
    tagged = commit(here, "tagged")
    git(here, "tag", "-a", "v1", "-m", "v1")
    later = commit(here, "later")
    git(here, "push", "-q", "origin", "v1", "work")
    kept = repository.ask_server()
    assert [repository.is_kept(number, kept) for number in (first, tagged, later)] == [True, True, False]


def test_what_this_machine_says_of_the_server_is_not_believed(here):
    first = git(here, "rev-parse", "HEAD").strip()
    never_sent = commit(here, "never sent")
    git(here, "tag", "v1")
    git(here, "update-ref", "refs/remotes/origin/main", never_sent)
    kept = repository.ask_server()
    assert [repository.is_kept(number, kept) for number in (first, never_sent)] == [True, False]


@pytest.mark.parametrize("name", ["refs/heads/main", "x/refs/tags/v1"])
def test_a_branch_with_the_name_of_main_or_of_a_tag_keeps_nothing(here, name):
    git(here, "checkout", "-q", "-b", "work")
    dropped = commit(here, "dropped")
    git(here, "push", "-q", "origin", f"work:refs/heads/{name}")
    assert not repository.is_kept(dropped, repository.ask_server())


def test_a_main_that_moved_on_the_server_is_followed_and_changes_no_name_here(here, tmp_path):
    first = git(here, "rev-parse", "HEAD").strip()
    git(tmp_path, "clone", "-q", "server", "other")
    second = commit(tmp_path / "other", "second")
    git(tmp_path / "other", "tag", "v1")
    git(tmp_path / "other", "push", "-q", "origin", "main", "v1")
    names = git(here, "show-ref")
    kept = repository.ask_server()
    assert [repository.is_kept(number, kept) for number in (first, second)] == [True, True]
    assert git(here, "show-ref") == names and not (here / ".git/FETCH_HEAD").exists()


@pytest.mark.parametrize("server", ["nowhere", "empty"])
def test_a_server_that_does_not_answer_is_named_and_nothing_is_supposed(here, tmp_path, server):
    git(tmp_path, "init", "-q", "--bare", "empty")
    git(here, "remote", "set-url", "origin", tmp_path / server)
    with pytest.raises(Stop, match="shows no main and no tag"):
        repository.ask_server()


def test_a_file_is_read_as_it_is_in_its_commit(here):
    (here / "first").write_bytes(b"one\r\n\xe9")
    git(here, "commit", "-q", "-a", "-m", "second")
    number = git(here, "rev-parse", "HEAD").strip()
    (here / "first").write_bytes(b"changed since")
    assert repository.read_file(number, "first") == b"one\r\n\xe9"
    assert repository.read_file(number, "missing") is None
