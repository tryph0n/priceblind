"""Makes the folder of the site, and shows it (`see`) or writes it for the server (`build`).

One function makes the folder: `make_site`. `see`, `build` and the tests use it. Only `build` runs `check_site`, because
this check needs the logs, a commit and the files that the server holds.
"""

import contextlib
import errno
import functools
import http.server
import os
import re
import shutil
import signal
import sys
import tempfile
from pathlib import Path

from benchmarks.stop import Stop
from results_page import charts, check_site, viewer, weights
from results_page.data import make_data, pack, read_data, write_json
from results_page.invented.answers import tell_answers
from results_page.invented.story import tell_effort_story, tell_repeat_story, tell_story
from results_page.rounds import PERSONS
from results_page.series_to_grade import read_series

ROOT = Path(__file__).resolve().parent.parent
NO_LOGS = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>No full record here</title>
<link rel="stylesheet" href="../styles/tokens.css">
<link rel="stylesheet" href="../styles/base.css">
</head>
<body>
<main><p class="lead">No full record here: <code>see</code> has no logs.</p></main>
</body>
</html>
"""


def make_site(out, data, logs=None, to_grade=None):
    """Write the site in `out`, a folder that is not there yet. data: the data file, as `make_data` gives it.

    logs: the folder of the logs that the runs name, for the viewer. Without it, the viewer is one page that says that
    there is none.

    to_grade: the answers to grade, as `make_to_grade` gives them. Without it, the site has no such file.
    """
    shutil.copytree(ROOT / check_site.SOURCE, out, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "docs" / check_site.FONTS, out / check_site.FONTS)
    (out / check_site.DATA).write_bytes(pack(write_json(data)))
    if to_grade is not None:
        (out / check_site.TO_GRADE).write_bytes(pack(write_json(to_grade)))
    if logs is None:
        (out / check_site.VIEWER).mkdir()
        (out / check_site.VIEWER / "index.html").write_text(NO_LOGS, encoding="utf-8")
    else:
        viewer.make_viewer(logs, sorted({run["log_file"] for run in data["runs"]}), out / check_site.VIEWER)


def add_charts_page(site):
    """Add the small page that draws the two forms of chart with invented figures. `build` does not have it.

    It has the policy of the page, so a chart that this policy refuses is not drawn here either.
    """
    out = site / "invented"
    out.mkdir()
    invented = ROOT / "results_page" / "invented"
    shutil.copy(invented / "charts.js", out)
    [policy] = re.findall('<meta http-equiv="Content-Security-Policy".*>', (site / "index.html").read_text("utf-8"))
    text = (invented / "charts.html").read_text(encoding="utf-8")
    (out / "charts.html").write_text(re.sub("<!-- The policy .* -->", policy, text), encoding="utf-8")


def invented_data():
    """The data file of the invented rounds, which nobody measured: what `see` shows, and the tests in a browser."""
    return make_invented(*tell_story())


def invented_repeat_data():
    """The data file of the invented repeat, apart from the other rounds, for tests of what the page does with it."""
    return make_invented(*tell_repeat_story())


def invented_effort_data():
    """The data file of the invented efforts of one model, apart from the other rounds too."""
    return make_invented(*tell_effort_story())


def make_invented(runs, answers):
    """The data file of invented rows. Its table of grades has one row for each grade of a person, as the real one."""
    grades = sum(answer["final_by"] == PERSONS for answer in answers)
    return make_data(runs, answers, None, is_invented=True, grades=grades)


INVENTED = {"rounds": invented_data, "repeat": invented_repeat_data, "efforts": invented_effort_data}


def stop_as_ctrl_c(*_):
    """Handle `kill` as Ctrl-C, so that `see` removes its folder when it is ended by a signal."""
    raise KeyboardInterrupt


def see(tables_folder, port, invented="rounds"):
    """Show the page on this machine until the person stops it.

    Without tables, it shows this story of INVENTED, and invented answers to grade.
    """
    is_invented = tables_folder is None
    data = INVENTED[invented]() if is_invented else read_data(tables_folder, None)
    with tempfile.TemporaryDirectory(prefix="results-page-see-") as folder:
        site = Path(folder, "site")
        make_site(site, data, to_grade=tell_answers() if is_invented else None)
        charts.write_charts(site / "charts")  # the forms as they are now, before `charts` writes them to be committed
        add_charts_page(site)
        with serve(site, port) as server:
            previous = signal.signal(signal.SIGTERM, stop_as_ctrl_c)
            try:
                address = f"http://127.0.0.1:{server.server_port}/"
                print(f"The page is at {address}  Press Ctrl-C to stop it")
                print(f"Its charts, with invented figures: {address}invented/charts.html")
                server.serve_forever()
            except KeyboardInterrupt:
                print()
            finally:
                signal.signal(signal.SIGTERM, previous)


class Quiet(http.server.SimpleHTTPRequestHandler):
    """A handler that serves a folder and writes nothing to the terminal."""

    def log_message(self, *_):
        """No line for each request."""


class Server(http.server.ThreadingHTTPServer):
    """A server that says nothing when a browser closes before it has a whole file: this is no fault."""

    def handle_error(self, request, client_address):
        """Print any other error, as the server of Python does."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)


def serve(site, port):
    """A server of this folder, on this machine only. It does not run until `serve_forever`."""
    handler = functools.partial(Quiet, directory=str(site))
    try:
        return Server(("127.0.0.1", port), handler)
    except OSError as problem:
        if problem.errno != errno.EADDRINUSE:
            raise
        raise Stop(f"The port {port} is taken. Give another one, or none") from None


def build(tables_folder, logs, commit, out, series=None):
    """Write the site that can be published in `out`, or stop and write nothing. It sends nothing.

    series: the folder of the runs and the name of the one whose answers a person will grade on the page, or None. What
    this command prints does not name it, because this person must not know which model answered.

    The site is made beside `out`, checked, and moved in one step: a refusal leaves no folder, and no
    parent folder that it made. A data file that makes the page slow to open gives a warning, and no refusal.
    """
    if out.exists():
        raise Stop(f"{out} is there already. Remove it, or give another folder")
    data = read_data(tables_folder, commit)
    to_grade = read_series(*series, data) if series else None
    made = [folder for folder in out.parents if not folder.exists()]  # the nearest first
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".site-", dir=out.parent) as draft:
            site = Path(draft, "site")
            make_site(site, data, logs, to_grade)
            check_site.check_site(site, logs)
            os.replace(site, out)
    except BaseException:
        for folder in made:
            with contextlib.suppress(OSError):  # a mkdir that failed halfway made only some of them
                folder.rmdir()
        raise
    print(f"{len(data['rounds'])} rounds, {len(data['runs'])} runs: {out}")
    if to_grade:
        print(f"{len(to_grade['answers'])} answers to grade, in the set {to_grade['set']}")
    if too_heavy := weights.weigh_data(out / check_site.DATA):
        print(f"Warning: {too_heavy}", file=sys.stderr)
