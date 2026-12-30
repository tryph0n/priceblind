"""The limits of weight of the page, from the sizes of its files. No browser is needed.

The opening is what the page loads before its first choice: index.html, the files that it names, the modules that they
import, and the fonts. It leaves out `data.json`, which grows with the rounds (`build` warns about it), and what a
module asks for later with `import()` or `fetch`: the chart library, the JSON and the layouts of the charts. A kB is
1000 bytes.

`weigh` gives the limits of the code, which `check` refuses to pass. `weigh_data` gives the one of `data.json`, for
`build`: more rounds are no fault, so it warns and still writes the site.
"""

import re

OPENING_LIMIT = 300_000
LIBRARY_LIMIT = 950_000
# The page reads data.json before it draws, and a static Space does not compress it. On the line of
# page_tests/measure.py, the opening took 0.78 s with 620 kB and 1.05 s with 910 kB: this is about one second.
DATA_LIMIT = 850_000
DATA = "data.json"
# The files that index.html names, and the modules that a module imports at once. The addresses of another site have a
# colon.
NAMED = re.compile(r'<(?:link|script)\b[^>]*\b(?:href|src)="([^":]+)"')
IMPORTED = re.compile(r'^(?:import|export)\b[^"();]*"(\.[^"]+)"', re.MULTILINE)


def sum_sizes(files):
    """The sum of the sizes of these files, in bytes."""
    return sum(file.stat().st_size for file in files)


def list_opening(site):
    """The files of the opening, but the fonts: the styles name them, and all of them are counted."""
    first = site / "index.html"
    found = {first}
    waiting = [site / name for name in NAMED.findall(first.read_text(encoding="utf-8"))]
    while waiting:
        file = waiting.pop().resolve()
        if file in found or file.suffix == ".woff2":
            continue
        found.add(file)
        if file.suffix == ".js":
            waiting += [file.parent / name for name in IMPORTED.findall(file.read_text(encoding="utf-8"))]
    return found


def weigh(site, fonts):
    """The sentences for the limits that are broken, or none. site: the folder results_page/site. fonts: docs/fonts."""
    site = site.resolve()
    problems = []
    opening_files = list_opening(site)
    opening = sum_sizes([*opening_files, *fonts.glob("*.woff2")])
    if opening > OPENING_LIMIT:
        biggest = max(opening_files, key=lambda file: file.stat().st_size)
        problems.append(
            f"The opening weighs {opening} bytes, over the limit of {OPENING_LIMIT}."
            f" Its biggest file is {biggest.relative_to(site)}."
        )
    library = sum_sizes(file for file in (site / "vendor").rglob("*") if file.is_file())
    if library > LIBRARY_LIMIT:
        problems.append(f"The chart library weighs {library} bytes, over the limit of {LIBRARY_LIMIT}.")
    return problems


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
