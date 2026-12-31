"""`python -m results_page check`: everything that the CI checks for the page, with the tools of this machine.

A tool that is missing or too old fails the check and names the command that installs it. A check never skips: a
skipped test looks like a success.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from results_page import weights

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "results_page"
# The oldest version that Node.js still maintains (https://github.com/nodejs/Release). 18 ended in April 2025 and 20 in
# April 2026, and no job of the CI proves an old version.
NODE_OLDEST = (22, 0)
INSTALL_NODE = "Install Node.js from https://nodejs.org/en/download"
INSTALL_TOOLS = "npm ci --prefix results_page"
INSTALL_GROUP = "uv run --group page"
INSTALL_BROWSER = f"{INSTALL_GROUP} playwright install --with-deps"
TOOLS = ("@biomejs/biome", "typescript")  # the packages of results_page/package.json, with their bin
TEST_FILES = ("test_results_page_*.py", "test_page_*.py")
BIN = PAGE / "node_modules" / ".bin"


def find_node(path=None):
    """The path of `node`, or None. path: the folders to search, by default those of PATH."""
    return shutil.which("node", path=path)


def node_problem(path=None):
    """The sentence for a Node that is missing or older than NODE_OLDEST, or None."""
    node = find_node(path)
    if node is None:
        return f"Node.js is not installed. {INSTALL_NODE} (version {NODE_OLDEST[0]}.{NODE_OLDEST[1]} or later)."
    asked = subprocess.run([node, "--version"], capture_output=True, text=True)
    if asked.returncode != 0:
        return f"`{node} --version` failed (exit {asked.returncode}). {INSTALL_NODE}."
    said = asked.stdout.strip()
    version = tuple(int(number) for number in said.removeprefix("v").split(".")[:2])
    if version < NODE_OLDEST:
        return f"Node.js {said} is too old: {NODE_OLDEST[0]}.{NODE_OLDEST[1]} or later is needed. {INSTALL_NODE}."
    return None


def tools_problem(page=PAGE):
    """The sentence for a checking tool that is not installed, or not at the version of package.json, or None."""
    wanted = json.loads((page / "package.json").read_text(encoding="utf-8"))["devDependencies"]
    for name in TOOLS:
        manifest = page / "node_modules" / name / "package.json"
        have = json.loads(manifest.read_text(encoding="utf-8"))["version"] if manifest.exists() else None
        if have != wanted[name]:
            here = f"{have} is here" if have else "none is installed"
            return f"{name} {wanted[name]} is needed and {here}. Type: {INSTALL_TOOLS}"
    return None


def browsers_problem(names):
    """The sentence for a browser of Playwright that does not start, or None. Each one is started and stopped."""
    try:
        from playwright.sync_api import Error, sync_playwright
    except ModuleNotFoundError:
        return f"Playwright is not installed. Type: {INSTALL_GROUP} python -m results_page check"

    with sync_playwright() as playwright:
        for name in names:
            try:
                getattr(playwright, name).launch().close()
            except Error as problem:
                return f"{name} does not start: {problem.message.splitlines()[0]}\nType: {INSTALL_BROWSER} {name}"
    return None


def run(name, command, cwd):
    """Run one check in front of the person and say if it passed."""
    print(f"== {name}", flush=True)
    # CI: a test that needs a tool fails here, as in the CI, and does not skip.
    done = subprocess.run(command, cwd=cwd, env=os.environ | {"CI": "1"})
    return done.returncode == 0


def check(webkit):
    """Run each check, then name those that failed. Returns the exit code. webkit: also test in WebKit."""
    browsers = ["chromium", "webkit"] if webkit else ["chromium"]
    problem = node_problem() or tools_problem() or browsers_problem(browsers)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    python = [sys.executable, "-m"]
    # test_results_page_*.py now; test_page_*.py for the figures, the comparison and the address
    bridge_tests = sorted(
        str(file.relative_to(ROOT)) for pattern in TEST_FILES for file in (ROOT / "tests").glob(pattern)
    )
    # On a failure, a trace and a picture are kept in test-results/, which the CI uploads.
    in_browser = ["--tracing=retain-on-failure", "--screenshot=only-on-failure"]
    in_browser += [f"--browser={name}" for name in browsers]
    steps = [
        ("biome", [str(BIN / "biome"), "check", "--error-on-warnings"], PAGE),
        ("types", [str(BIN / "tsc"), "-p", "jsconfig.json"], PAGE),
        ("ruff", [*python, "ruff", "check", "results_page", "page_tests"], ROOT),
        ("ruff format", [*python, "ruff", "format", "--check", "results_page", "page_tests"], ROOT),
        ("tests of the code", [*python, "pytest", "-q", *bridge_tests], ROOT),
        ("tests in a browser", [*python, "pytest", "-q", "page_tests", *in_browser], ROOT),
    ]
    failed = [name for name, command, folder in steps if not run(name, command, folder)]
    print("== weights", flush=True)
    parts = weights.weigh(PAGE / "site", ROOT / "docs" / "fonts")
    print("\n".join(part.describe() for part in parts))
    if any(part.is_over() for part in parts):
        failed.append("weights")
    if failed:
        print(f"Failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("Every check passed")
    return 0
