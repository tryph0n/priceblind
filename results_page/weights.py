"""The limits of weight of the page, from the sizes of its files. No browser is needed.

The opening is what the page loads before its first choice: index.html, the files that it names, the modules that they
import, and the fonts. It leaves out `data.json`, which grows with the rounds (`build` warns about it), and what a
module asks for later with `import()` or `fetch`: what each tab shows, the chart library, the JSON and the layouts of
the charts. A kB is 1000 bytes.

A tab adds what it loads when it opens, with what a module of it asks for later, such as the open answer. Without a
limit on it, a weight could leave the opening and still make the visitor wait.

`weigh` gives the weights of the code, whose limits `check` refuses to pass. `weigh_data` gives the one of `data.json`,
for `build`: more rounds are no fault, so it warns and still writes the site.
"""

import re
from typing import NamedTuple

OPENING_LIMIT = 300_000
TAB_LIMIT = 150_000  # an eighth of a second on the line of page_tests/measure.py
LIBRARY_LIMIT = 950_000
# The page reads data.json before it draws, and a static Space does not compress it. On the line of
# page_tests/measure.py, the opening took 0.78 s with 620 kB and 1.05 s with 910 kB: this is about one second.
DATA_LIMIT = 850_000
DATA = "data.json"
# The files that index.html names, and the modules that a module imports at once. The addresses of another site have a
# colon.
NAMED = re.compile(r'<(?:link|script)\b[^>]*\b(?:href|src)="([^":]+)"')
IMPORTED = re.compile(r'^(?:import|export)\b[^"();]*"(\.[^"]+)"', re.MULTILINE)
# The file that asks for what each tab shows. An entry for each, on one line or more:
# `explore: { code: () => import("./a.js"), styles: [...`
TABS = "screens/tab-content.js"
TAB = re.compile(r"^  (\w+): \{\s*code: (.*?)\},$", re.MULTILINE | re.DOTALL)
# What a module asks for later: another module, but not the name of its types, or the address of a stylesheet.
LATER = re.compile(r'import\("(\.[^"]+)"\)(?!\.)|"(\.[^"]+\.css)"')


class Weight(NamedTuple):
    """A part of the page: its bytes and those that it can have."""

    name: str
    size: int
    limit: int
    biggest: str

    def is_over(self):
        """Is it over its limit?"""
        return self.size > self.limit

    def describe(self):
        """The line for a person."""
        line = f"{self.name}: {self.size} bytes, for a limit of {self.limit}"
        return f"{line}. OVER: its biggest file is {self.biggest}" if self.is_over() else line


def sum_sizes(files):
    """The sum of the sizes of these files, in bytes."""
    return sum(file.stat().st_size for file in files)


def follow(files, find_next):
    """These files, and all those that they lead to. find_next: the files that a module names, from it and its text."""
    found, waiting = set(), list(files)
    while waiting:
        file = waiting.pop().resolve()
        if file in found or file.suffix == ".woff2":
            continue
        found.add(file)
        if file.suffix == ".js":
            waiting += find_next(file, file.read_text(encoding="utf-8"))
    return found


def list_imports(module, text):
    """The modules that a module imports at once."""
    return [module.parent / name for name in IMPORTED.findall(text)]


def list_later(module, text):
    """The files that a text of a module asks for later."""
    return [module.parent / (code or style) for code, style in LATER.findall(text)]


def list_opening(site):
    """The files of the opening, but the fonts: the styles name them, and all of them are counted."""
    first = site / "index.html"
    named = [site / name for name in NAMED.findall(first.read_text(encoding="utf-8"))]
    return follow([first, *named], list_imports)


def list_tabs(site):
    """The files that each tab adds to the opening, from the name of the tab."""
    module, opening = site / TABS, list_opening(site)

    def list_added(file, text):
        # A tab can show another one, through the module that asks for each: that one is weighed on its own line.
        return [] if file in opening else list_imports(file, text) + list_later(file, text)

    return {
        name: follow(list_later(module, asked), list_added) - opening
        for name, asked in TAB.findall(module.read_text(encoding="utf-8"))
    }


def weigh(site, fonts):
    """Each part of the page with its bytes, its limit and its biggest file. fonts: the folder docs/fonts."""
    site = site.resolve()
    opening = list_opening(site)
    library = [file for file in (site / "vendor").rglob("*") if file.is_file()]
    parts = [
        ("The opening", [*opening, *fonts.glob("*.woff2")], OPENING_LIMIT, opening),
        *((f"The tab {name}", files, TAB_LIMIT, files) for name, files in list_tabs(site).items()),
        ("The chart library", library, LIBRARY_LIMIT, library),
    ]
    return [
        Weight(name, sum_sizes(files), limit, str(max(own, key=lambda file: file.stat().st_size).relative_to(site)))
        for name, files, limit, own in parts
    ]


def weigh_data(file):
    """The sentence for a data.json over its limit, or None. file: the one of a site that is made."""
    size = file.stat().st_size
    if size <= DATA_LIMIT:
        return None
    return (
        f"{DATA} weighs {size} bytes, over the limit of {DATA_LIMIT}. The site is written, but it may take more than a"
        " second to open. What to do: put the texts of the answers in a file for each round, which the page loads when"
        " they are read. After many rounds this is not enough: what stays in the file is then over the limit too."
    )
