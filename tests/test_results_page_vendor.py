"""The copied libraries are the files that their libraries.json names, each with its licence.

A visitor runs the code of those of the charts, and a developer that of the tests in a browser.
"""

import hashlib
import json

import pytest

from results_page import check_code

# Each folder, with words of the licence that all its libraries have.
VENDORS = {
    check_code.PAGE / "site" / "vendor": "Neither the name of the copyright holder",
    check_code.ROOT / "page_tests" / "vendor": "Mozilla Public License, version 2.0",
}


def read_list(vendor):
    return json.loads((vendor / "libraries.json").read_text(encoding="utf-8"))


each_library = pytest.mark.parametrize(
    ("vendor", "library"),
    [pytest.param(vendor, library, id=library["name"]) for vendor in VENDORS for library in read_list(vendor)],
)


def read_sha256(content):
    return hashlib.sha256(content).hexdigest()


def find_licence(vendor, library):
    return vendor / f"{library['name']}.LICENSE.txt"


@each_library
def test_a_library_is_the_file_of_its_sha256(vendor, library):
    assert read_sha256((vendor / library["file"]).read_bytes()) == library["sha256"]


def test_the_interpreter_is_the_published_file_but_for_the_line_that_is_written():
    [vendor, *_] = VENDORS
    [library] = [library for library in read_list(vendor) if "changed" in library]
    ours, changed = (vendor / library["file"]).read_bytes(), library["changed"]
    published = ours.replace(changed["our_line"].encode(), changed["published_line"].encode())
    assert read_sha256(published) == changed["published_sha256"]


@each_library
def test_a_library_has_the_text_of_its_licence(vendor, library):
    assert VENDORS[vendor] in find_licence(vendor, library).read_text(encoding="utf-8")


@pytest.mark.parametrize("vendor", VENDORS, ids=lambda vendor: vendor.parent.name)
def test_the_folder_holds_only_the_libraries_of_the_list(vendor):
    libraries = read_list(vendor)
    listed = {library["file"] for library in libraries} | {find_licence(vendor, library).name for library in libraries}
    assert {file.name for file in vendor.iterdir()} == listed | {"libraries.json"}
