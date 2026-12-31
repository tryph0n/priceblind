"""The libraries of the charts are the files that libraries.json names, each with its licence.

A visitor runs their code.
"""

import hashlib
import json

import pytest

from results_page import check_code

VENDOR = check_code.PAGE / "site" / "vendor"
LIBRARIES = json.loads((VENDOR / "libraries.json").read_text(encoding="utf-8"))
each_library = pytest.mark.parametrize("library", LIBRARIES, ids=lambda library: library["name"])


def read_sha256(content):
    return hashlib.sha256(content).hexdigest()


def find_licence(library):
    return VENDOR / f"{library['name']}.LICENSE.txt"


@each_library
def test_a_library_is_the_file_of_its_sha256(library):
    assert read_sha256((VENDOR / library["file"]).read_bytes()) == library["sha256"]


def test_the_interpreter_is_the_published_file_but_for_the_line_that_is_written():
    [library] = [library for library in LIBRARIES if "changed" in library]
    ours, changed = (VENDOR / library["file"]).read_bytes(), library["changed"]
    published = ours.replace(changed["our_line"].encode(), changed["published_line"].encode())
    assert read_sha256(published) == changed["published_sha256"]


@each_library
def test_a_library_has_the_text_of_its_licence(library):
    assert "Neither the name of the copyright holder" in find_licence(library).read_text(encoding="utf-8")


def test_the_folder_holds_only_the_libraries_of_the_list():
    listed = {library["file"] for library in LIBRARIES} | {find_licence(library).name for library in LIBRARIES}
    assert {file.name for file in VENDOR.iterdir()} == listed | {"libraries.json"}
