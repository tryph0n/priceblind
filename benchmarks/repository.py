"""What git and the server know of this repository. Nothing here changes a branch, a tag or a file of it."""

import subprocess
from pathlib import Path

from benchmarks.stop import Stop

FOLDER = Path(__file__).resolve().parents[1]
SERVER = "origin"  # the name that `git clone` gives to where the repository comes from


def git(*words, text=True):
    """What git answers, or None: not installed, no repository here, or it refuses. text: False for the exact bytes."""
    try:
        done = subprocess.run(["git", "-C", FOLDER, *words], capture_output=True, text=text, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return done.stdout


def read_file(commit, path):
    """The bytes of a file as they are in this commit, or None."""
    return git("cat-file", "blob", f"{commit}:{path}", text=False)


def ask_server():
    """The numbers of what the server keeps for ever: the end of `main`, and each tag.

    The copy of its branches on this machine is not asked: it can be old, and a tag here may never have been sent.
    """
    listed = git("ls-remote", SERVER, "refs/heads/main", "refs/tags/*")
    lines = [line.split("\t") for line in (listed or "").splitlines()]
    # git compares only the end of a name: a branch can be called x/refs/tags/1.
    # A tag with a message has a second line, for its commit: git finds it from the first.
    kept = [
        number
        for number, name in lines
        if name == "refs/heads/main" or (name.startswith("refs/tags/") and not name.endswith("^{}"))
    ]
    if not kept:
        raise Stop(f"The server of this repository shows no main and no tag. To see why, type: git ls-remote {SERVER}")
    if any(git("cat-file", "-e", number) is None for number in kept):
        # By their numbers, and with no tag: git writes no name here, only the commits that are missing.
        git("fetch", "--no-tags", "--no-write-fetch-head", SERVER, *kept)
    return kept


def list_versions(path, kept):
    """The commits that changed what is under this path, from the last one, among those of `ask_server` and before."""
    # --full-history: git leaves out a branch whose change was undone before its merge, and everybody can read it still.
    return (git("log", "--format=%H", "--full-history", *kept, "--", path) or "").split()


def is_kept(commit, kept):
    """Is it one of these commits, or before one of them? No, when git cannot say it. kept: from `ask_server`."""
    return any(git("merge-base", "--is-ancestor", commit, number) is not None for number in kept)
