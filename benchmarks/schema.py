"""The only module that reads schema.toml: which runs the tables can hold, and what each column accepts."""

import json
import re
import reprlib
import tomllib
from datetime import date
from pathlib import Path

from pydantic import AwareDatetime, ConfigDict, ValidationError, create_model

from benchmarks import private
from benchmarks.stop import Stop, read

SCHEMA = Path(__file__).with_name("schema.toml")
TYPES = {
    "VARCHAR": str,
    "VARCHAR[]": list[str],
    "BIGINT": int,
    "DOUBLE": float,
    "BOOLEAN": bool,
    "DATE": date,
    "TIMESTAMPTZ": AwareDatetime,
    "JSON": dict | list | str | float | bool,
}


def load():
    return read(SCHEMA, lambda path: tomllib.loads(path.read_text(encoding="utf-8")))


def check_version(version, path):
    """Stop at a run that gives other meanings to the same names, or that has names of a later program."""
    ours = load()["version"]
    known = re.fullmatch(r"\d+\.\d+\.\d+", str(version)) and numbers(version) <= numbers(ours)
    if not known or numbers(version)[0] != numbers(ours)[0]:
        raise Stop(
            f"{path} has the version {version} of the tables, and {SCHEMA.name} is {ours}. This program reads a run"
            " with the same first number that is not newer: use the commit of this repository that made the run"
        )


def check(model, row, source):
    """Give the row as the model of pydantic reads it, or stop at the first value that it refuses.

    This value is shown short: it can be a whole screen. An e-mail or a key is not shown: a terminal is copied in
    reports.
    """
    try:
        return model.model_validate_json(json.dumps(row))
    except ValidationError as error:
        wrong = error.errors()[0]
        column, found = " ".join(map(str, wrong["loc"][:1])), wrong["input"]
        raise Stop(
            f"{source}: {'a private name' if private.find_forms(column) else column} does not fit {model.__name__}."
            f" {wrong['msg']}. Found: {'something private' if private.find_forms(str(found)) else reprlib.repr(found)}."
            f" What each column holds is in benchmarks/{SCHEMA.name}"
        ) from None


def check_facts(facts, source):
    """Stop at a fact that the table of the runs would refuse, when only a part of its columns is known.

    For a run that has not begun: its log never changes, so the tables would refuse it for ever.
    """
    schema = load()
    known = {name: column for name, column in schema["runs"].items() if name in facts}
    Table("runs", schema | {"runs": known}).add(facts, source)


def numbers(version):
    return tuple(map(int, version.split(".")))


class Table:
    """The rows of one table. Each one is checked when it comes in."""

    def __init__(self, name, schema):
        self.name, self.columns, self.left_out, self.rows = name, schema[name], schema["left_out"][name], []
        types = {
            column: (TYPES[facts["type"]] | None if "empty" in facts else TYPES[facts["type"]], ...)
            for column, facts in self.columns.items()
        }
        # Without the last setting, pydantic keeps the names that begin with model_ for itself.
        checks = ConfigDict(strict=True, extra="forbid", protected_namespaces=())
        self.model = create_model(name, __config__=checks, **types)

    def add(self, row, source):
        """source: the file of this row, for the message. A column that the row does not have is newer: it is empty."""
        row = dict.fromkeys(self.columns) | {name: row[name] for name in row if name not in self.left_out}
        check(self.model, row, source)
        self.rows.append(row)

    def write(self, base, path):
        """One Parquet file for all the rows. base: a connection of DuckDB."""
        types = {name: facts["type"] for name, facts in self.columns.items()}
        # Sorted keys: the results page compares the options of two runs as text, for its rounds and a filter.
        rows = base.sql(
            "SELECT row.* FROM (SELECT unnest(from_json_strict(?, ?)) AS row)",
            params=[json.dumps(self.rows, sort_keys=True), json.dumps([types])],
        )
        rows.write_parquet(str(path))
