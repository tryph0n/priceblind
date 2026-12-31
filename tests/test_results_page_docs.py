"""The docs of results_page/ name files that exist, and each file that a person can change.

The files come from git and the names from the docs: no list is kept here.
"""

import re
import subprocess

import pytest

from results_page.check_code import PAGE, ROOT

GUIDE, RECIPES = PAGE / "README.md", PAGE / "RECIPES.md"
LINK = re.compile(r"\]\(([^)#:]+)(?:#[^)]*)?\)")  # to a file: the address of a site has a colon
NAME = re.compile(r"`([\w./-]+(?:\.(?:py|js|json|css|md|toml|html)|/))`")  # `fields.py`, `site/calc/`


def find_links(doc):
    """The files that the links of a doc of results_page/ lead to."""
    return {(PAGE / link).resolve() for link in LINK.findall(doc.read_text(encoding="utf-8"))}


@pytest.mark.parametrize("doc", [GUIDE, RECIPES], ids=lambda doc: doc.name)
def test_each_file_that_a_doc_names_exists(doc):
    linked, names = find_links(doc), NAME.findall(doc.read_text(encoding="utf-8"))
    assert linked and names, "the patterns find nothing"
    assert [str(file) for file in linked if not file.exists()] == []
    known = {file.name for file in linked}  # `load.js` beside its link
    assert [name for name in names if name not in known and not any((at / name).exists() for at in (PAGE, ROOT))] == []


def test_the_table_of_the_guide_has_each_file_or_the_folder_that_holds_it():
    """A folder stands for the files that are directly in it, so a new folder needs its own row."""
    rows = [row for row in GUIDE.read_text(encoding="utf-8").splitlines() if row.startswith("| [")]
    named = {name for row in rows for name in re.findall(r"\[([^\]]+)\]", row.replace("\\", ""))}
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=PAGE, capture_output=True, text=True, check=True)
    files = set(filter(None, listed.stdout.split("\0"))) - {GUIDE.name, RECIPES.name}
    missing = {file for file in files if not {file, f"{file.rpartition('/')[0]}/"} & named}
    assert files and missing == set()
