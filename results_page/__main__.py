"""The commands of the page: see it, build it, send it, write the forms of its charts, and check its code.

uv run --group page python -m results_page see
uv run --group page python -m results_page build --tables T --logs L --commit HASH --out OUT [--to-grade RUNS SERIES]
uv run --env-file FILE --group page python -m results_page send --site OUT --logs L --public
uv run --group page python -m results_page charts
uv run --group page python -m results_page check
"""

import argparse
import re

from benchmarks.stop import Stop, whole_path
from results_page import charts, check_code, make_site, send_site

LOCAL = "local"


def read_commit(text):
    """The commit that the page names, or None for tables that are in no commit."""
    if text != LOCAL and not re.fullmatch("[0-9a-f]{40}", text):
        raise argparse.ArgumentTypeError(f"give the 40 signs of a commit of the dataset, or {LOCAL}")
    return None if text == LOCAL else text


def main():
    given = read_command()
    if given.command == "check":
        raise SystemExit(check_code.check(given.webkit))
    if given.command == "send":
        send_site.send(given.site, given.logs, given.public)
        return
    try:
        if given.command == "see":
            make_site.see(given.tables, given.port, given.invented)
        elif given.command == "charts":
            charts.write_charts(charts.COMMITTED)
        else:
            # argparse has one type for the two words, and only the first one is a folder.
            to_grade = given.to_grade and (whole_path(given.to_grade[0]), given.to_grade[1])
            make_site.build(given.tables, given.logs, given.commit, given.out, to_grade)
    except Stop as problem:
        raise SystemExit(f"{problem}\nNothing was written") from None


def read_command():
    parser = argparse.ArgumentParser(prog="python -m results_page", description=__doc__.partition("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    see = commands.add_parser("see", help="show the page, with invented rounds or with the tables of this machine")
    shown = see.add_mutually_exclusive_group()
    shown.add_argument("--tables", type=whole_path, help="the folder of runs.parquet and answers.parquet, to show them")
    shown.add_argument(
        "--invented",
        choices=make_site.INVENTED,
        default="rounds",
        help="which invented rounds: all the ordinary cases, a repeat, or the efforts of one model",
    )
    see.add_argument("--port", type=int, default=0, help="the port on this machine; by default, one that is free")
    build = commands.add_parser("build", help="write the site for the server, after the check. It sends nothing")
    build.add_argument("--tables", type=whole_path, required=True, help="the folder of the public tables")
    build.add_argument("--logs", type=whole_path, required=True, help="the folder of the logs that the tables name")
    build.add_argument(
        "--commit", type=read_commit, required=True, help=f"the commit of the dataset, 40 signs, or {LOCAL}"
    )
    build.add_argument("--out", type=whole_path, required=True, help="the folder to write: it must not be there")
    build.add_argument(
        "--to-grade",
        nargs=2,
        metavar=("RUNS", "SERIES"),
        help="also show the answers of this series, for a person to grade them: the folder of the runs, then its name",
    )
    send = commands.add_parser("send", help=f"send the site to {send_site.SPACE}, after the check")
    send.add_argument("--site", type=whole_path, required=True, help="the folder that build wrote")
    send.add_argument("--logs", type=whole_path, required=True, help="the folder of the logs that build was given")
    send.add_argument(
        "--public", action="store_true", help="send it: everybody can read it, for ever. Without it, say what changes"
    )
    commands.add_parser("charts", help="write the forms of charts.py in site/charts/, to commit them")
    check = commands.add_parser(
        "check", help="run everything that the CI checks for the page: its code, weights, tests"
    )
    check.add_argument(
        "--webkit", action="store_true", help="also run in WebKit the tests of the journeys that need it"
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
