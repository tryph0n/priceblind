"""Exports the diagrams of docs/diagrams/, and names those that a change of the code touches. Guide: its README.md

uv run python tests/diagrams.py export [NAME ...]     # makes the PNG of each source again, with draw.io desktop
uv run python tests/diagrams.py touched [BASE]        # what to read again after the changes since BASE, or main

`find_problems` compares the sources, the PNG files, the index and the pages: tests/test_diagrams.py runs it in the CI.
"""

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote_to_bytes

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "docs/diagrams"
INDEX = f"{FOLDER}/README.md"
SECTION = re.compile(r"^### `([\w-]+)`\n(.*?)(?=^#{2,3} |\Z)", re.MULTILINE | re.DOTALL)
LINK = re.compile(r"\]\(([^)#:]+)(?:#[^)]*)?\)( \(planned\))?")  # to a file: the address of a site has a colon
SHOWN = re.compile(r"([\w-]+)\.drawio\.png")


class Entry(NamedTuple):
    """What the index says of one diagram. The paths start at the root of the repository."""

    pages: dict[str, bool]  # each page that shows it, and True when it is only planned
    code: list[str]  # the files that it depends on. A folder ends with "/"


def git(root: Path, *command: str) -> list[str]:
    listed = subprocess.run(["git", *command, "-z"], cwd=root, stdout=subprocess.PIPE, text=True, check=True)
    return [name for name in listed.stdout.split("\0") if name]


def read_index(root: Path) -> dict[str, Entry]:
    entries = {}
    for name, text in SECTION.findall((root / INDEX).read_text(encoding="utf-8")):
        links: dict[str, dict[str, bool]] = {"Shown on": {}, "Code": {}}
        for label, found in links.items():
            line = re.search(rf"^- \*\*{label}:\*\* (.*(?:\n  .*)*)", text, re.MULTILINE)
            for link, planned in LINK.findall(line[1] if line else ""):
                path = os.path.relpath(root / FOLDER / link, root) + "/" * link.endswith("/")
                found[path] = bool(planned)
        entries[name] = Entry(links["Shown on"], list(links["Code"]))
    return entries


def embedded_source(png: bytes) -> bytes | None:
    """The source that draw.io kept in this PNG, or None."""
    at = 8
    while at + 8 <= len(png):
        length, kind = struct.unpack(">I4s", png[at : at + 8])
        keyword, _, rest = png[at + 8 : at + 8 + length].partition(b"\0")
        if kind == b"zTXt" and keyword == b"mxGraphModel":
            try:
                return unquote_to_bytes(zlib.decompress(rest[1:]))
            except zlib.error:
                return None
        at += 12 + length
    return None


def check_files(folder: Path, name: str) -> Iterator[str]:
    source, png = folder / f"{name}.drawio", folder / f"{name}.drawio.png"
    if not source.exists() or not png.exists():
        yield f"{name}: {png.name if source.exists() else source.name} is missing"
        return
    text = source.read_bytes()
    try:
        ET.fromstring(text)
    except ET.ParseError as error:
        yield f"{name}: the source is broken, {error}"
    if embedded_source(png.read_bytes()) != text:
        yield f"{name}: the PNG does not come from this source, export it again"


def find_problems(root: Path) -> list[str]:
    """What is wrong in the diagrams of this repository, in its index and in the pages that show them."""
    problems, index = [], read_index(root)
    names = {file.name.split(".")[0] for file in (root / FOLDER).glob("*.drawio*")}
    problems += [f"{name}: not in the index" for name in sorted(names - set(index))]
    for name in sorted(names | set(index)):
        problems += check_files(root / FOLDER, name)
    pages = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "*.md", "*.html")
    shown = {
        (name, page)
        for page in pages
        if page != INDEX and (root / page).exists()
        for name in SHOWN.findall((root / page).read_text(encoding="utf-8"))
    }
    listed = {(name, page) for name, entry in index.items() for page in entry.pages}
    problems += [f"{name}: {page} shows it, and the index does not say so" for name, page in sorted(shown - listed)]
    for name, entry in index.items():
        if not entry.code:
            problems.append(f"{name}: the index names no code")
        problems += [f"{name}: {path} does not exist" for path in entry.code if not (root / path).exists()]
        for page, is_planned in entry.pages.items():
            if not (root / page).exists():
                problems.append(f"{name}: {page} does not exist")
            elif is_planned == ((name, page) in shown):
                problems.append(
                    f"{name}: {page} shows it, remove (planned)" if is_planned else f"{name}: {page} does not show it"
                )
    return problems


def find_touched(index: dict[str, Entry], changed: list[str]) -> dict[str, list[str]]:
    """For each diagram that depends on a changed file, these files."""
    touched = {
        name: [
            file
            for file in changed
            if any(file == path or (path[-1] == "/" and file.startswith(path)) for path in code)
        ]
        for name, (_, code) in index.items()
    }
    return {name: files for name, files in touched.items() if files}


def export(names: list[str]) -> None:
    if not shutil.which("drawio"):
        sys.exit("The command drawio is missing. Install draw.io desktop: github.com/jgraph/drawio-desktop/releases")
    # draw.io waits without end for this bus on WSL2.
    env = {name: value for name, value in os.environ.items() if name != "DBUS_SESSION_BUS_ADDRESS"}
    screen = [] if env.get("DISPLAY") else ["xvfb-run", "-a"]
    folder = ROOT / FOLDER
    for name in names or sorted(file.stem for file in folder.glob("*.drawio")):
        # Twice the size, for a sharp text on a phone. -e keeps the source in the PNG.
        options = ["--no-sandbox", "-x", "-f", "png", "-e", "-b", "10", "-s", "2"]
        files = ["-o", str(folder / f"{name}.drawio.png"), str(folder / f"{name}.drawio")]
        subprocess.run([*screen, "drawio", *options, *files], env=env, check=True, capture_output=True, timeout=60)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export").add_argument("names", nargs="*", metavar="NAME")
    commands.add_parser("touched").add_argument("base", nargs="?", default="main", metavar="BASE")
    given = parser.parse_args()
    if given.command == "export":
        export(given.names)
        sys.exit("\n".join(find_problems(ROOT)) or 0)
    changed = git(ROOT, "diff", "--name-only", "--merge-base", given.base)
    changed += git(ROOT, "ls-files", "--others", "--exclude-standard")
    for name, files in find_touched(read_index(ROOT), changed).items():
        print(f"{name}: {', '.join(files)}")


if __name__ == "__main__":
    main()
