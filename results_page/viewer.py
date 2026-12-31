"""Makes the viewer of Inspect AI over the logs that the page shows. The page opens one answer in it, in a new tab."""

import io
import json
import re
import tempfile
from pathlib import Path

from inspect_ai.log import bundle_log_dir, read_eval_log

from benchmarks import logs
from benchmarks.stop import Stop

# What the page of the viewer lets a browser do, as it was read for this version of Inspect AI. The hashes of its own
# scripts are left out, because each version has others.
POLICY = (
    "default-src 'none'; script-src 'self' 'sha256' 'sha256' 'wasm-unsafe-eval'; worker-src 'self'; "
    "style-src-elem 'self'; style-src-attr 'unsafe-inline'; img-src 'self' data:; media-src data:; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'"
)
# The icons of the viewer are in fonts over 100 kB, and Hugging Face answers a request for a large binary file with a
# redirect to a host of its own, which the policy of Inspect AI blocks. A font runs no code, and
# `connect-src` stays closed.
OWN_FONTS = "font-src 'self'"
FONTS_OF_THE_SERVER = "font-src 'self' https://*.hf.co"
HEADER = re.compile(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)"')
LISTING = "logs/listing.json"  # made by Inspect AI: the names of the logs and their dates
# Hugging Face keeps a larger file apart: https://huggingface.co/docs/hub/repositories-getting-started
LARGEST = 10_000_000


def make_viewer(folder, names, out):
    """Write in `out` a static viewer of these logs only. It checks none of them: see `check_site` of check_site.py.

    No log in it describes the machine that made it, also when the one in `folder` does.

    names: the logs, as the column log_file of the tables names them in `folder`.

    The viewer holds them as text. Hugging Face answers a request for a larger archive with a redirect to another host,
    which the viewer refuses to follow, and serves a text itself.
    """
    with tempfile.TemporaryDirectory(prefix="results-page-") as copies:
        for name in names:
            path = (folder / name).resolve()
            if not path.is_relative_to(folder.resolve()) or not path.is_file():
                raise Stop(f"{name} is in the tables and not in {folder}")
            content = logs.without_machine(path.read_bytes(), "json")
            if len(content) > LARGEST:
                raise Stop(
                    f"{name} has more than {LARGEST // 1_000_000} MB as text. Hugging Face would keep it on another"
                    " host, where the viewer cannot read it"
                )
            copy = Path(copies, name).with_suffix(".json")
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(content)
        bundle(Path(copies), out)


def convert(content, old, new):
    """The bytes of a log in another form of Inspect AI: `eval` is an archive, and `json` a text.

    Only to check a log: it keeps the facts on the machine, or the check would not see them. `without_machine` of
    benchmarks/logs.py writes a public one.
    """
    return logs.to_bytes(read_eval_log(io.BytesIO(content), format=old), new)


def bundle(folder, out):
    """Write in `out` the viewer of all the logs of this folder. The same logs give the same files, byte for byte."""
    bundle_log_dir(str(folder), str(out))
    first = out / "index.html"
    # Inspect writes in it where the logs were on this machine.
    text = first.read_text(encoding="utf-8").replace(json.dumps(str(folder)), '"logs"')
    check_policy(text)
    first.write_text(let_the_icons_come(text), encoding="utf-8")
    listing = out / LISTING
    listing.write_text(sort_names(listing.read_text(encoding="utf-8")), encoding="utf-8")


def sort_names(text):
    """The list of the logs, by name. Inspect AI writes it in an order that changes from one time to the next."""
    return json.dumps(json.loads(text), indent=2, sort_keys=True, ensure_ascii=False)


def let_the_icons_come(text):
    """The page of the viewer, with a policy that also lets a font come from the host where Hugging Face keeps it."""
    if (found := text.count(OWN_FONTS)) != 1:
        raise Stop(
            f"viewer/index.html: the viewer of Inspect AI has {OWN_FONTS} {found} times, and not once: its icons would"
            " be lost online. Read the page, then change let_the_icons_come in results_page/viewer.py"
        )
    return text.replace(OWN_FONTS, FONTS_OF_THE_SERVER)


def check_policy(text):
    """As Inspect AI writes it, the viewer reads its own host only. Nobody would see that a new version allows more."""
    found = HEADER.findall(text)
    if [re.sub(r"'sha256-[^']*'", "'sha256'", policy) for policy in found] != [POLICY]:
        raise Stop(
            "viewer/index.html: the viewer of Inspect AI has another content policy than the one that was read for this"
            " page. Read the new one, then change POLICY in results_page/viewer.py"
        )
