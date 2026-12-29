"""The replies of the AI graders on disk, in the folder `graders` of the data: a file for each day and grader.

graders.py writes them. A line keeps a reply as it came, with the grade read from it, and nothing changes it later.
"""

import io
import json

from benchmarks import sheet
from benchmarks.stop import read, write_whole

PLACE = "graders"  # the folder of the replies, in the data
TRIES = 2  # replies without a form, or calls without an answer, for each screen and grader. Then a person reads it
# A line of a file of replies. planted: the name of the planted answer, or None. The hashes: see `Grader`.
# grade: the marks as in the files of `grades`, or None, and `problem` says why.
KEPT = (
    "screen_sha256",
    "question_key",
    "planted",
    "grader",
    "grader_sha256",
    "instructions_sha256",
    "rule_sha256",
    "model_asked",
    "model_served",
    "asked_at",
    "seconds",
    "reply",
    "grade",
    "problem",
)


def keep(data, line):
    """Add this line to the file of its day, in one move: these replies were paid, and a cut file would lose them."""
    path = data / PLACE / f"{line['asked_at'][:10]}-{line['grader']}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    before = path.read_bytes() if path.exists() else b""
    # In ASCII: a reply can hold half of an emoji, which UTF-8 cannot write.
    added = json.dumps({name: line[name] for name in KEPT}).encode() + b"\n"
    write_whole(path, lambda draft: draft.write_bytes(before + added))


def load(data):
    """Each line of each file, the oldest first."""
    paths = sorted((data / PLACE).glob("*.jsonl"))
    lines = [line for path in paths for line in read(path, lambda path: parse(path.read_text(encoding="utf-8")))]
    return sorted(lines, key=lambda line: line["asked_at"])


def parse(text):
    lines = [json.loads(line) for line in io.StringIO(text)]
    if any(line.keys() != set(KEPT) for line in lines):
        raise ValueError(f"a line needs exactly {', '.join(KEPT)}")
    if any(line["grade"] and line["grade"].keys() != set(sheet.MARKS) for line in lines):
        raise ValueError(f"a grade needs exactly {', '.join(sheet.MARKS)}")
    return lines


def find_tries(kept, answer, grader):
    """What this grader said of this screen, with the key, the rule and the prompt of today."""
    names = ("screen_sha256", "question_key", "grader_sha256", "instructions_sha256")
    seen = (answer["screen_sha256"], answer["question_key"], grader.sha256, grader.instructions_sha256)
    return [line for line in kept if tuple(line[name] for name in names) == seen]


def is_settled(tries):
    """A failure of the provider takes no try from the forms, nor a bad form from the calls: three calls at most."""
    replies = sum(bool(line["reply"]) for line in tries)
    return any(line["grade"] for line in tries) or max(replies, len(tries) - replies) >= TRIES
