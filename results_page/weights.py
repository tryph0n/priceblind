"""The limits of weight of the page, from the sizes of its files. No browser is needed.

The opening is what the page loads before its first choice: each file of the site but `data.json` (it grows with the
rounds, and `build` warns about it), the chart library and the JSON of the charts (Explore asks for them once the
opening is drawn), and the fonts. A kB is 1000 bytes.

`weigh` gives the limits of the code, which `check` refuses to pass. `weigh_data` gives the one of `data.json`, for
`build`: more rounds are no fault, so it warns and still writes the site.
"""

from pathlib import Path

OPENING_LIMIT = 300_000
LIBRARY_LIMIT = 950_000
# The page reads data.json before it draws, and a static Space does not compress it. On the line of
# page_tests/measure.py, the opening took 0.78 s with 620 kB and 1.05 s with 910 kB: this is about one second.
DATA_LIMIT = 850_000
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
