"""Writes invented rows as the public tables, for the tests that read the files of the tables."""

import json

import duckdb

from benchmarks import schema


def write_tables(folder, runs, answers, grades=()):
    """Tables of the present schema in this folder, as benchmarks.history does. An absent column is empty."""
    folder.mkdir(exist_ok=True)
    loaded = schema.load()
    with duckdb.connect() as base:
        for name, rows in (("runs", runs), ("answers", answers), ("grades", grades)):
            types = {column: facts["type"] for column, facts in loaded[name].items()}
            query = "SELECT row.* FROM (SELECT unnest(from_json_strict(?, ?)) AS row)"
            filled = [
                dict.fromkeys(types)
                | {column: json.loads(row[column]) if is_json(types, column, row) else row[column] for column in row}
                for row in rows
            ]
            made = base.sql(query, params=[json.dumps(filled, default=str), json.dumps([types])])
            made.write_parquet(str(folder / f"{name}.parquet"))
    return folder


def is_json(types, column, row):
    return types[column] == "JSON" and row[column] is not None
