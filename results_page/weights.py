"""The limits of weight of the page, from the sizes of its files. No browser is needed.

The opening is what the page loads before its first choice: index.html, the files that it names, the modules that they
import, and the fonts. The page to grade, noter.html, has its own opening, counted in the same way. An opening leaves
out the data file, which its page names too but which grows with the rounds (`build` warns about it), and what a module
asks for later with `import()` or `fetch`: what each tab shows, the chart library, the JSON and the layouts of the
charts. A kB is 1000 bytes.
"""

import re
from typing import NamedTuple

from results_page import check_site

OPENING_LIMIT = 300_000
# A person opens this page on a phone, away from a good line, and must not wait. On the line of page_tests/measure.py,
# with 100 invented answers to grade (nine, repeated), a phone opened it in 0.43 s with 293 kB and in 0.54 s with
# 393 kB, and a desk in 0.37 s and 0.47 s: with this weight, both open it within half a second.
TO_GRADE_LIMIT = 300_000
TAB_LIMIT = 150_000  # an eighth of a second on the line of page_tests/measure.py
LIBRARY_LIMIT = 650_000
# The page reads its data before it draws. On the line of page_tests/measure.py, a phone opened it in 0.86 s with 290 kB
# and in 1.52 s with 910 kB, and a desk in 0.72 s and 1.25 s: with this weight, both open it within a second.
DATA_LIMIT = 420_000
TO_GRADE_PAGE = "noter.html"
# The files that a page names, and the modules that a module imports at once. The addresses of another site have a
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


def list_opening(site, page="index.html"):
    """The files of the opening of a page, but the fonts: the styles name them, and all of them are counted."""
    first = site / page
    named = set(NAMED.findall(first.read_text(encoding="utf-8"))) - {str(check_site.DATA), str(check_site.TO_GRADE)}
    return follow([first, *(site / name for name in named)], list_imports)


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
    opening, to_grade = list_opening(site), list_opening(site, TO_GRADE_PAGE)
    fonts = list(fonts.glob("*.woff2"))
    library = [file for file in (site / "vendor").rglob("*") if file.is_file()]
    parts = [
        ("The opening", [*opening, *fonts], OPENING_LIMIT, opening),
        ("The page to grade", [*to_grade, *fonts], TO_GRADE_LIMIT, to_grade),
        *((f"The tab {name}", files, TAB_LIMIT, files) for name, files in list_tabs(site).items()),
        ("The chart library", library, LIBRARY_LIMIT, library),
    ]
    return [
        Weight(name, sum_sizes(files), limit, str(max(own, key=lambda file: file.stat().st_size).relative_to(site)))
        for name, files, limit, own in parts
    ]


def weigh_data(file):
    """The sentence for a data file over its limit, or None. file: the one of a site that is made."""
    size = file.stat().st_size
    if size <= DATA_LIMIT:
        return None
    return (
        f"{file.name} weighs {size} bytes, over the limit of {DATA_LIMIT}. The site is written, but it may take more"
        " than a second to open. What to do: put the texts of the answers, which are most of this weight, in a file for"
        " each round, which the page loads when they are read."
    )
