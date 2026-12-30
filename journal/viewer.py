"""Makes the viewer of Inspect AI over the logs that the page shows. The page opens one answer in it, in a new tab."""

import json
import re
import tempfile
from pathlib import Path

from inspect_ai.log import bundle_log_dir, read_eval_log, write_eval_log

from benchmarks.stop import Stop

# What the page of the viewer lets a browser do, as it was read for this version of Inspect AI. The hashes of its own
# scripts are left out, because each version has others.
POLICY = (
    "default-src 'none'; script-src 'self' 'sha256' 'sha256' 'wasm-unsafe-eval'; worker-src 'self'; "
    "style-src-elem 'self'; style-src-attr 'unsafe-inline'; img-src 'self' data:; media-src data:; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'"
)
HEADER = re.compile(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"')
# Hugging Face keeps a larger file apart: https://huggingface.co/docs/hub/repositories-getting-started
LARGEST = 10_000_000


def make_viewer(folder, names, out):
    """Write in `out` a static viewer of these logs only. It checks none of them: see `check_site` of private.py.

    names: the logs, as the column log_file of the tables names them in `folder`.

    The viewer holds them as text. Hugging Face answers a request for a larger archive with a redirect to another host,
    which the viewer refuses to follow, and serves a text itself.
    """
    with tempfile.TemporaryDirectory(prefix="journal-") as place:
        for name in names:
            path = (folder / name).resolve()
            if not path.is_relative_to(folder.resolve()) or not path.is_file():
                raise Stop(f"{name} is in the tables and not in {folder}")
            write_text(path, Path(place, name).with_suffix(".json"), name)
        bundle_log_dir(place, str(out))
        first = out / "index.html"
        # Inspect writes in it where the logs were on this machine.
        text = first.read_text(encoding="utf-8").replace(json.dumps(place), '"logs"')
    check_policy(text)
    first.write_text(text, encoding="utf-8")


def write_text(path, copy, name):
    copy.parent.mkdir(parents=True, exist_ok=True)
    write_eval_log(read_eval_log(str(path)), str(copy), format="json")
    if copy.stat().st_size > LARGEST:
        raise Stop(
            f"{name} has more than {LARGEST // 1_000_000} MB as text. Hugging Face would keep it on another host, where"
            " the viewer cannot read it"
        )


def check_policy(text):
    """The viewer reads its own host only, and nobody would see that a new version of Inspect AI allows more."""
    found = HEADER.findall(text)
    if [re.sub(r"'sha256-[^']*'", "'sha256'", policy) for policy in found] != [POLICY]:
        raise Stop(
            "viewer/index.html: the viewer of Inspect AI has another content policy than the one that was read for this"
            " page. Read the new one, then change POLICY in journal/viewer.py"
        )
