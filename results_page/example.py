"""The example of the tab Data: code that loads the files, in Python and in SQL, and what it prints.

A visitor copies the code, so it reads the same files as the page: those of the commit that the page shows, or the
folder `tables` of the machine that made them.
"""

from benchmarks.credit import DATASET

ROWS = 6  # so the example stays short when the rounds add up
QUERY = """\
SELECT r.model_id, r.shop_id, count(*) AS questions,
       count(a.{kind}_answered) AS graded,
       count(*) FILTER (a.{kind}_result = 'right') AS right_answers
FROM '{files}/runs.parquet' r
JOIN '{files}/answers.parquet' a USING (run_id)
WHERE a.attempt = 1 AND r.finished
  AND r.mark IS NULL AND r.withdrawn_on IS NULL{no_repeat}
GROUP BY r.started_at, r.run_id, r.model_id, r.shop_id
ORDER BY r.started_at DESC, r.run_id
LIMIT {rows}"""
NO_REPEAT = "\n  AND r.repeat = 0 -- a repeat asks an older round again"


def make_example(runs, of_run, commit):
    """The code, the kind of grades that it reads, and the rows that it prints, as FIELDS of fields.py says.

    It reads the grades that count when one of the runs that it prints has some, and else the provisional ones: the two
    never share a figure. It leaves out the repeats, as the page does by itself: its rows do not say that they are one.
    The query says so only when there are some, because older tables do not have this column.

    runs: those that a figure counts. of_run: {run_id: its answers}. commit: that of the dataset, or None.
    """
    firsts = {run["run_id"]: [one for one in of_run.get(run["run_id"], ()) if one["attempt"] == 1] for run in runs}
    asked = sorted((run for run in runs if firsts[run["run_id"]] and not run["repeat"]), key=lambda run: run["run_id"])
    latest = sorted(asked, key=lambda run: run["started_at"], reverse=True)[:ROWS]
    has_final = any(one["final_answered"] is not None for run in latest for one in firsts[run["run_id"]])
    kind = "final" if has_final else "provisional"
    no_repeat = NO_REPEAT if any(run["repeat"] for run in runs) else ""
    files = f"hf://datasets/{DATASET}@{commit}/tables" if commit else "tables"
    return {
        "python": write_python(files, kind, no_repeat),
        "sql": QUERY.format(files=files, kind=kind, no_repeat=no_repeat, rows=ROWS) + ";",
        "grades": kind,
        "prints": [count_run(run, firsts[run["run_id"]], kind) for run in latest],
    }


def write_python(files, kind, no_repeat):
    """The query in Python, with the address of the files once, above it."""
    query = QUERY.format(files="{files}", kind=kind, no_repeat=no_repeat, rows=ROWS)
    return f'import duckdb\n\nfiles = "{files}"\nprint(duckdb.sql(f"""\n{query}\n"""))'


def count_run(run, firsts, kind):
    return {
        "model_id": run["model_id"],
        "shop_id": run["shop_id"],
        "questions": len(firsts),
        "graded": sum(one[f"{kind}_answered"] is not None for one in firsts),
        "right_answers": sum(one[f"{kind}_result"] == "right" for one in firsts),
    }
