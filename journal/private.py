"""Checks each file of the site before it is published: what is on a server cannot be taken back.

The rules are those of benchmarks.backup, so a refusal names the file and the kind of what is wrong, never the words.
"""

import io
import json
import tempfile
from pathlib import Path

from inspect_ai.log import read_eval_log, write_eval_log

from benchmarks import backup, logs, private

SOURCE = Path(__file__).parent / "site"
SEARCHED = (".html", ".css", ".js", ".json", ".md", ".txt")
FONT = ".woff2"
# The code of Inspect AI, the same for everybody. Its numbers and the addresses of its authors would be findings.
OF_INSPECT = Path("viewer/assets")
OF_LOGS = Path("viewer/logs")
LISTING = OF_LOGS / "listing.json"  # made by Inspect: the names of the logs and their dates


def check_site(folder, data):
    """Stop, with each reason, when a file of this folder must not be published.

    folder: the whole site, with the viewer in `viewer`. data: where its logs were read, a name that must be nowhere.
    """
    checked = backup.Check(data)
    places = [path.relative_to(folder) for path in sorted(folder.rglob("*")) if path.is_file()]
    places = [place for place in places if not place.is_relative_to(OF_INSPECT)]
    public = list_public_forms()
    for place in places:
        if is_log(place):
            public |= checked.attempt(place.as_posix(), check_log, folder / place, checked.values) or set()
    for place in places:
        if not is_log(place):
            checked.attempt(place.as_posix(), check_file, folder / place, place, checked.values, public)
    checked.end()


def is_log(place):
    """Inspect keeps a log in an archive, or as text in JSON."""
    return place.suffix == ".eval" or (place.suffix == ".json" and place.is_relative_to(OF_LOGS) and place != LISTING)


def list_public_forms():
    """What has the form of a number of somebody in the code of the page, that everybody can read: a constant."""
    code = [path for path in SOURCE.rglob("*") if path.suffix in SEARCHED]
    return set().union(*(private.find_forms(path.read_text(encoding="utf-8")) for path in code))


def check_log(path, values):
    """Refuse a log that is not a public copy, or that holds a private text. Give what is public in its shop."""
    content = path.read_bytes()
    if path.suffix == ".json":  # the text that leaves is searched, and not what Inspect understands of it
        texts, content = {"its text": content.decode()}, pack(content)
    else:
        texts = backup.read_archive(content)
    run, answers = logs.read_run(path, content)
    # The first looks where Inspect reads these facts today, the second everywhere.
    if not logs.is_public_copy(content, content) or any(map(names_machine, map(json.loads, texts.values()))):
        raise backup.Refusal("it describes the machine that asked. Take the log of the public dataset")
    # HEAD and not what the server holds: the dataset did ask the server, and this command makes no request.
    public = backup.read_shop(run, answers, ["HEAD"])
    backup.search({"its name": path.name} | texts, values, public)
    return public


def pack(content):
    """The archive of a log in text: the rules of benchmarks.logs read no other form."""
    with tempfile.TemporaryDirectory(prefix="journal-") as folder:
        path = Path(folder, "log.eval")
        write_eval_log(read_eval_log(io.BytesIO(content), format="json"), str(path), format="eval")
        return path.read_bytes()


def names_machine(value):
    """Is there a `deployment` with something in it, at any depth?"""
    if isinstance(value, dict):
        return value.get("deployment") is not None or any(map(names_machine, value.values()))
    return isinstance(value, list) and any(map(names_machine, value))


def check_file(path, place, values, public):
    backup.search({"its name": place.as_posix()}, values, public)
    if place.suffix == FONT:
        return
    if place.suffix not in SEARCHED:
        raise backup.Refusal("this kind of file is not known here, so nobody can say what it holds")
    text = path.read_text(encoding="utf-8")
    if place.suffix == ".json":
        # Without its decimal numbers: a cost has the digits of a bank account, and nobody writes a private text there.
        text = json.dumps(json.loads(text, parse_float=lambda _: None), ensure_ascii=False)
    backup.search({"its text": text}, values, public)
