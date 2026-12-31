"""How a command of this folder ends with one line for the person who typed it, and reads and writes its files."""

import argparse
import csv
import os
import signal
import sys
from contextlib import contextmanager
from pathlib import Path


class Stop(Exception):
    """Something that the person can put right. The text says what."""


@contextmanager
def note_interrupt():
    """Give the list of the reasons to stop, where Ctrl+C writes: the question in progress, already paid, is kept.

    A second Ctrl+C ends the program at once, as a closed terminal does.
    """
    # Not the output, which can be a file. Taken now: see `ask_the_rest` of run.py.
    reasons, terminal = [], sys.stderr

    def note(*_):
        reasons.append("Stopped from the keyboard")
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        say("\nStopping after this question, to keep its answer. Ctrl+C again: stop now, and lose it", terminal)

    before = signal.signal(signal.SIGINT, note)
    try:
        yield reasons
    finally:
        signal.signal(signal.SIGINT, before)


@contextmanager
def nothing_sent():
    """What a command does before it sends anything: a stop there ends it with one line that says so."""
    try:
        yield
    except Stop as problem:
        raise SystemExit(f"{problem}\nNothing was sent") from None
    except KeyboardInterrupt:
        raise SystemExit("\nStopped from the keyboard. Nothing was sent") from None


def say(text, screen):
    """Show a line at once. False: nobody reads it any more, because Ctrl+C also ends the `tee` after a pipe.

    An error here would lose the answer that was just paid.
    """
    try:
        print(text, file=screen, flush=True)
    except BrokenPipeError:
        # Or Python fails again when it ends: https://docs.python.org/3/library/signal.html#note-on-sigpipe
        os.dup2(os.open(os.devnull, os.O_WRONLY), screen.fileno())
        return False
    return True


def reader_number(text):
    """The number of a reader, for argparse: a name would be published with the grades."""
    if not text.isdecimal():
        raise argparse.ArgumentTypeError("a number, not a name: the grades can be published")
    return int(text)


def whole_path(text):
    """A folder that a person types, for argparse: `~` and `..` are followed once, here."""
    return Path(text).expanduser().resolve()


def read(path, parse):
    """Every file that a person can write comes through here: one plain message when it is missing or broken."""
    try:
        return parse(path)
    except (OSError, LookupError, TypeError, ValueError, AttributeError, SyntaxError, csv.Error) as error:
        raise Stop(
            f"{path} cannot be used. Is it there, in UTF-8, without a typing mistake? {type(error).__name__}: {error}"
        ) from None


def write_whole(path, write):
    """Put a file in place in one move: a stop or a full disk leaves the old file, never half of the new one.

    write: gets the draft beside the file, and writes it.
    """
    draft = path.with_suffix(".tmp")
    write(draft)
    os.replace(draft, path)


@contextmanager
def alone(path, message):
    """One command with this lock at a time. A second one gets a Stop with this message, and does nothing.

    The system frees the lock when the command ends, also when it is killed. The file stays, and says nothing.
    """
    import fcntl  # not on Windows, where the commands that spend nothing must start

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        opened = path.open("a")
    except OSError as error:
        raise Stop(
            f"{path.parent} cannot be made or written in ({type(error).__name__}). If it, or a folder above it, is a"
            " file, move this file away. A command with --data also takes another folder there"
        ) from None
    with opened as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop(message) from None
        yield
