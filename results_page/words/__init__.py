"""The words of the page, one file for each screen, so that two screens can change at the same time.

Each file holds `WORDS`, {name: text}. A text can have holes: "{seen} right of {total}". The page asks for a word by the
name of its file and its own name ("explore.lead"), and fills its holes (`say` in site/parts/words.js). A new file is
found with no other change.

A few words are not here, because they must be on the page when its data are not: those of site/index.html, "Loading the
rounds", and the sentences for a file that did not come or has another format (`PROBLEMS` in site/data/load.js).
"""

import pkgutil
import re
from importlib import import_module

from benchmarks.stop import Stop

HOLE = re.compile(r"\{[a-z_]+\}")


def load():
    """All the words, as data.json holds them: [{key, text}, ...]."""
    files = [file.name for file in pkgutil.iter_modules(__path__)]
    return [
        {"key": f"{file}.{name}", "text": check_text(f"{file}.{name}", text)}
        for file in files
        for name, text in import_module(f"{__name__}.{file}").WORDS.items()
    ]


def check_text(key, text):
    """The text, or a stop that names its word: with a hole badly written, the visitor would read the braces."""
    if not text or re.search("[{}]", HOLE.sub("", text)):
        raise Stop(f"The word {key} is empty or has a hole that is not written as {{name}}: {text!r}")
    return text
