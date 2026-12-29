"""The provisional grades: what one AI reader said in a round made to tune the program, where no person grades.

They show progress and prove nothing: this reader passed no test. So they have their own folder, `provisional` in the
data, beside the `grades` of the persons, and only the tables of history.py read them. No verdict does.

A file JSONL for each session, one grade on each line: see `Grade`. A correction is a new file, and the last one counts.
"""

import io
import json
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, Field, StringConstraints

from benchmarks import schema, sheet
from benchmarks.stop import read

PLACE = "provisional"  # the folder of these grades, in the data


def refuse_number(moment):
    """pydantic reads a text of digits as seconds since 1970: 20270623 would be a day of 1970, and an older grade would
    count in its place.
    """
    if not re.match(r"\d{4}-\d\d-\d\d[Tt ]", str(moment)):
        raise ValueError("it needs a date and an hour as in RFC 3339, like 2027-06-23T08:00:00Z")
    return moment


class Grade(BaseModel, strict=True, extra="forbid"):
    """A line of a file. The first two names say what was read, as in the files of `grades`."""

    screen_sha256: str
    question_key: str
    # developer/model. The number of a person, reader-1, does not fit: their grade goes in `grades`, where it counts.
    reader: Annotated[str, StringConstraints(pattern=r"^[\w.-]+/[\w.-]+$")]
    graded_at: Annotated[AwareDatetime, Field(strict=False), BeforeValidator(refuse_number)]
    answered: Literal[0, 1, 2]
    harm: list[Literal[sheet.HARMS]] | None  # None: this reader did not say which kinds of mistakes it saw


def load(data):
    """The last grade of each screen for each key: {(screen_sha256, question_key): grade}."""
    lines = []
    for path in sorted((data / PLACE).glob("*.jsonl")):
        for line in read(path, lambda path: parse(path.read_text(encoding="utf-8"))):
            lines.append((schema.check(Grade, line, path).graded_at, line))
    ordered = sorted(lines, key=lambda one: one[0])  # not the text: two files can write their hours in other zones
    return {(line["screen_sha256"], line["question_key"]): line for _, line in ordered}


def parse(text):
    return [json.loads(line) for line in io.StringIO(text)]  # not splitlines(): see `parse_session` of sheet.py


def find(answer, grades):
    """The provisional grade of this answer for the key that it has now, or None."""
    return grades.get((answer["screen_sha256"], answer["question_key"]))
