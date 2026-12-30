"""The two limits of weight of the page, from the sizes of its files. No browser is needed.

The opening is what the page loads before its first choice: each file of the site but `data.json` (it grows with the
rounds, and `build` warns about it), the chart library and the JSON of the charts (Explore asks for them once the
opening is drawn), and the fonts. A kB is 1000 bytes.
"""

from pathlib import Path

OPENING_LIMIT = 300_000
LIBRARY_LIMIT = 950_000
LATER = ("vendor", "charts")  # the folders of the site that the opening does not load
DATA = "data.json"


def sum_sizes(files):
    """The sum of the sizes of these files, in bytes."""
    return sum(file.stat().st_size for file in files)


def weigh(site, fonts):
    """The sentences for the limits that are broken, or none. site: the folder results_page/site. fonts: docs/fonts."""
    problems = []
    opening_files = [
        file
        for file in site.rglob("*")
        if file.is_file() and file.relative_to(site).parts[0] not in LATER and file.relative_to(site) != Path(DATA)
    ]
    opening = sum_sizes([*opening_files, *fonts.glob("*.woff2")])
    if opening > OPENING_LIMIT:
        biggest = max(opening_files, key=lambda file: file.stat().st_size, default=None)
        problems.append(
            f"The opening weighs {opening} bytes, over the limit of {OPENING_LIMIT}."
            + (f" The biggest file of the site is {biggest.relative_to(site)}." if biggest else "")
        )
    library = sum_sizes(file for file in (site / "vendor").rglob("*") if file.is_file())
    if library > LIBRARY_LIMIT:
        problems.append(f"The chart library weighs {library} bytes, over the limit of {LIBRARY_LIMIT}.")
    return problems
