"""Reads what the page needs from the tables of `python -m benchmarks.history`.

What each column holds is in benchmarks/schema.toml.
"""

from datetime import UTC, datetime

import duckdb

from benchmarks.stop import Stop

RUNS = (
    *("run_id", "series", "started_at", "finished", "mark", "withdrawn_on", "withdrawn_reason", "log_file"),
    *("model_id", "model_asked", "model_options", "timeout", "provider", "host", "serving"),
    *("input_usd_per_mtok", "output_usd_per_mtok", "cache_read_usd_per_mtok", "cache_write_usd_per_mtok"),
    *("program_commit", "program_sha256"),
    *("shop_id", "shop_sha256", "shop_type", "shop_language", "shop_products", "questions", "questions_sha256"),
)
ANSWERS = (
    *("run_id", "question_id", "attempt", "question", "question_kind", "question_key", "screen", "messages"),
    *("model_served", "cut", "cost_usd", "wait_seconds", "error"),
    *("final_answered", "final_harm", "final_by", "final_rule_sha256"),
    *("provisional_answered", "provisional_harm", "provisional_reader"),
    *("final_result", "final_fault_group", "provisional_result", "provisional_fault_group", "removed_reasons"),
)


def load(folder):
    """The rows of the runs and of the answers: ([{column: value}, ...], [{column: value}, ...])."""
    return read_table(folder / "runs.parquet", RUNS), read_table(folder / "answers.parquet", ANSWERS)


def count_grades(folder):
    """How many rows the table of the grades of the persons has."""
    return len(read_table(folder / "grades.parquet", ("screen_sha256",)))


def read_table(path, columns):
    """Only these columns, in the order of the file. A time is in UTC, and a value in JSON stays a text."""
    if not path.is_file():
        raise Stop(f"{path} is not there. python -m benchmarks.history makes the tables")
    with duckdb.connect() as base:
        try:
            table = base.read_parquet(str(path))
            if missing := [name for name in columns if name not in table.columns]:
                raise Stop(
                    f"{path} is older than this page: it has no {', '.join(missing)}. Make the tables again with"
                    " python -m benchmarks.history"
                )
            rows = table.project(", ".join(columns)).fetchall()
        except duckdb.Error as error:
            raise Stop(f"{path} cannot be read: {error}") from None
    return [
        {
            name: value.astimezone(UTC) if isinstance(value, datetime) else value
            for name, value in zip(columns, row, strict=True)
        }
        for row in rows
    ]
