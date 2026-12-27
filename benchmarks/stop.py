"""What ends a command of this folder with one line for the person who typed it."""

import csv
import os
import signal
import sys
from contextlib import contextmanager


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


def read(path, parse):
    """Every file that a person can write comes through here: one plain message when it is missing or broken."""
    try:
        return parse(path)
    except (OSError, LookupError, TypeError, ValueError, AttributeError, SyntaxError, csv.Error) as error:
        raise Stop(
            f"{path} cannot be used. Is it there, in UTF-8, without a typing mistake? {type(error).__name__}: {error}"
        ) from None
