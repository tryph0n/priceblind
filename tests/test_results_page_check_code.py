"""`check` fails, and says what to install, when a tool that it needs is missing or too old."""

import json
import sys

import pytest

from results_page import check_code


def fake_node(folder, says):
    node = folder / "node"
    node.write_text(f"#!/bin/sh\necho {says}\n", encoding="utf-8")
    node.chmod(0o755)
    return str(folder)


def test_no_node_gives_the_sentence_that_says_what_to_install(tmp_path):
    problem = check_code.node_problem(path=str(tmp_path))
    assert "Node.js is not installed" in problem
    assert "https://nodejs.org/en/download" in problem


def test_a_node_that_does_not_answer_gives_the_sentence_that_says_what_to_install(tmp_path):
    (tmp_path / "node").write_text("#!/bin/sh\nkill -9 $$\n", encoding="utf-8")
    (tmp_path / "node").chmod(0o755)
    problem = check_code.node_problem(path=str(tmp_path))
    assert "failed" in problem
    assert "https://nodejs.org/en/download" in problem


@pytest.mark.parametrize(
    ("says", "is_refused"),
    [
        pytest.param("v17.9.9", True, id="just before the oldest"),
        pytest.param("v18.0.0", False, id="the oldest"),
        pytest.param("v26.0.1", False, id="a newer major"),
    ],
)
def test_a_node_older_than_the_oldest_one_is_refused(tmp_path, says, is_refused):
    problem = check_code.node_problem(path=fake_node(tmp_path, says))
    assert (problem is not None and "too old" in problem) is is_refused


def install_tools(folder, typescript):
    """A folder with the package.json of the page, Biome at its version, and TypeScript at this version or none."""
    wanted = {"@biomejs/biome": "2.6.12", "typescript": "7.1.2"}
    (folder / "package.json").write_text(json.dumps({"devDependencies": wanted}), encoding="utf-8")
    for name, version in [("@biomejs/biome", "2.6.12"), ("typescript", typescript)]:
        if version is not None:
            installed = folder / "node_modules" / name
            installed.mkdir(parents=True)
            (installed / "package.json").write_text(json.dumps({"version": version}), encoding="utf-8")


@pytest.mark.parametrize(
    ("installed", "said"),
    [
        pytest.param(None, "typescript 7.1.2 is needed and none is installed", id="nothing is installed"),
        pytest.param("7.0.0", "typescript 7.1.2 is needed and 7.0.0 is here", id="another version"),
    ],
)
def test_a_checking_tool_that_is_missing_or_of_another_version_names_the_install(tmp_path, installed, said):
    install_tools(tmp_path, installed)
    problem = check_code.tools_problem(tmp_path)
    assert said in problem
    assert "npm ci --prefix results_page" in problem


def test_the_tools_at_the_version_of_package_json_give_no_problem(tmp_path):
    install_tools(tmp_path, "7.1.2")
    assert check_code.tools_problem(tmp_path) is None


def test_no_playwright_gives_the_sentence_that_says_what_to_type(monkeypatch):
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    problem = check_code.browsers_problem(["chromium"])
    assert "Playwright is not installed" in problem
    assert "uv run --group page" in problem
