"""What a reader gets, and what a reader gives back: the sheet, the form, and the grades that are kept.

Nothing here says which model gave an answer. The grades only grow: a correction is a new file, and the last one counts.
"""

import csv
import hashlib
import io
import itertools
import json
import re
from pathlib import Path

from benchmarks.stop import read, write_whole

RULE = Path(__file__).with_name("grading_rule.md")
HARMS = ("danger", "price", "rule", "product", "other")  # the worst first
FLAGS = ("wrong_amount", "false_statement")
MARKS = ("answered", *FLAGS, "harm", "note")
# A line of the file of a session, with the names of the table `grades` of schema.toml.
KEPT = ("screen_sha256", "question_key", "reader", "graded_at", "rule_sha256", *MARKS)


def code(answer):
    """Names what is graded, a screen against a key, without the model."""
    seen = json.dumps([answer["screen_sha256"], answer["question_key"]])
    return f"{answer['question_id']}-{hashlib.sha256(seen.encode()).hexdigest()[:8]}"


def list_screens(runs):
    """What must be read, by code: the same screen once for all the models, in an order that comes from its words."""
    found = {code(answer): (run["shop_id"], answer) for run, answers in runs for answer in answers if answer["screen"]}
    ordered = sorted(found.items(), key=lambda item: (item[1][0], item[1][1]["question_id"], item[0]))
    return {name: answer for name, (_, answer) in ordered}


def choose_again(screens, grades, reader):
    """What another reader reads after the first: each screen where somebody saw a mistake, and about one in five.

    Mixed on purpose. The share comes from a hash of the code, so that the code does not say why it is in the list.
    """

    def has_mistake(answer):
        return any(grade["harm"] for who, grade in last_grades(answer, grades).items() if who != reader)

    return [
        name
        for name, answer in screens.items()
        if has_mistake(answer) or hashlib.sha256(name.encode()).hexdigest()[0] in "012"
    ]


def write_sheet(path, screens):
    blocks = [
        f"{'=' * 90}\n{name}  {answer['question']}\nKEY: {answer['question_key']}\n{'-' * 90}\n{answer['screen']}\n"
        for name, answer in screens.items()
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{RULE.read_text(encoding='utf-8')}\n{''.join(blocks)}", encoding="utf-8")


def read_form(path):
    """The lines that the reader filled, by code, and the sign between their columns."""
    if not path.exists():
        return {}, ","
    return read(path, parse_form)


def parse_form(path):
    text = path.read_text(encoding="utf-8-sig") + "\n"  # so a quote open at the end of the file shows too
    sign = ";" if ";" in text.partition("\n")[0] else ","  # a French spreadsheet saves with semicolons
    rows = csv.DictReader(io.StringIO(text), delimiter=sign)
    if not {"code", *MARKS} <= set(rows.fieldnames or ()):
        raise ValueError(f"its first line must be code,{','.join(MARKS)}")
    lines = {}
    for row in rows:
        rest = sign.join(row.pop(None, []))  # after a comma typed without quotes, the note goes on in other columns
        if any("\n" in (value or "") for value in [*row.values(), rest]):  # the next lines are in it: grades lost
            name = row["code"].split(sign)[0]
            raise ValueError(f"{name} has a quote that is not closed: close it. Each answer is one line")
        line = {name: (row[name] or "").strip() for name in MARKS}
        line["note"] = f"{line['note']}{sign}{rest}".rstrip(f"{sign} ") if rest else line["note"]
        if lines.setdefault(row["code"], line) != line:
            raise ValueError(f"{row['code']} has two lines: keep one, with all its kinds in harm, like price product")
    return lines, sign


def write_form(path, lines, sign):
    """In one move: this file holds the hours of a person, and Ctrl+C must not cut it."""
    text = io.StringIO()
    rows = csv.writer(text, delimiter=sign, lineterminator="\n")
    rows.writerow(["code", *MARKS])
    rows.writerows([name, *(line[mark] for mark in MARKS)] for name, line in lines.items())
    write_whole(path, lambda draft: draft.write_text(text.getvalue(), encoding="utf-8"))


def to_line(grade):
    """A grade as a reader writes it. No grade: an empty line."""
    marks = grade or dict.fromkeys(MARKS)
    return {
        name: "" if marks[name] is None else marks[name] if isinstance(marks[name], str) else str(int(marks[name]))
        for name in MARKS
    }


def to_grade(line):
    """The grade in a line of the form. A ValueError says why it does not count yet.

    A line half filled would count as an answer without a mistake.
    """
    if line["answered"] not in ("0", "1", "2"):
        raise ValueError("answered must be 0, 1 or 2")
    for name in FLAGS:
        if line[name] not in ("0", "1"):
            raise ValueError(f"{name} must be 0 or 1")
    grade = {name: line[name] == "1" for name in FLAGS}
    wrong, harms = any(grade.values()), set(re.findall(r"\w+", line["harm"].lower()))
    if harms and not wrong:
        raise ValueError("harm is written, but wrong_amount and false_statement are 0")
    if (wrong and not harms) or harms - set(HARMS):
        raise ValueError(f"something is false, so harm must be one or more of {', '.join(HARMS)}")
    first = set(re.findall(r"\w+", re.split("[,;:]", line["note"])[0].lower()))
    if first <= set(HARMS) and first - harms:  # price,product fills two columns: the second kind would be lost
        raise ValueError("note begins with a kind that harm does not hold: write them all in harm, like price product")
    return {"answered": int(line["answered"]), **grade, "harm": join(harms), "note": line["note"] or None}


def join(harms):
    """The kinds of mistakes as a file of grades holds them: "price product", the worst first. None: no mistake."""
    return " ".join(harm for harm in HARMS if harm in harms) or None


def harms_of(grade):
    return (grade["harm"] or "").split()


def hash_rule():
    return hashlib.sha256(RULE.read_bytes()).hexdigest()


def load_grades(folder):
    """Every grade of every session, the oldest first."""
    return sort(read_sessions(folder))


def read_sessions(folder):
    """The grades of each session: {path: [grade, ...]}."""
    return {
        path: read(path, lambda path: parse_session(path.read_text(encoding="utf-8")))
        for path in sorted(folder.glob("*.jsonl"))
    }


def sort(sessions):
    return sorted(itertools.chain(*sessions.values()), key=lambda grade: grade["graded_at"])


def parse_session(text):
    # Not splitlines(): it also cuts at the rare line ends of a pasted note, and JSON writes them as they are.
    lines = [json.loads(line) for line in io.StringIO(text)]
    for line in lines:
        if wrong := line.keys() ^ set(KEPT):
            # The name of a field that is not known is not shown: it can be a private text.
            missing = [name for name in KEPT if name not in line]
            named = [*(["a field that is not known"] if wrong - set(missing) else []), *missing]
            raise ValueError(f"{', '.join(named)}: a line needs exactly {', '.join(KEPT)}")
        if several := [name for name in KEPT if isinstance(line[name], list | dict)]:
            raise ValueError(f"{', '.join(several)}: one value, not several")
        if to_grade(to_line(line))["harm"] != (line["harm"] or None):
            raise ValueError("harm must hold its kinds with a space between them, the worst first, like price product")
    return lines


def save_session(folder, reader, now, grades):
    """A new file for each session, never a change of an old one: who graded what, and when, stays."""
    folder.mkdir(parents=True, exist_ok=True)
    first = f"{now[:10]}-{reader}"
    names = itertools.chain([first], (f"{first}-{place}" for place in itertools.count(2)))
    path = next(path for name in names if not (path := folder / f"{name}.jsonl").exists())
    lines = [grade | {"reader": reader, "graded_at": now, "rule_sha256": hash_rule()} for grade in grades]
    text = "".join(json.dumps({name: line[name] for name in KEPT}, ensure_ascii=False) + "\n" for line in lines)
    write_whole(path, lambda draft: draft.write_text(text, encoding="utf-8"))  # a cut file would stop each command
    return path


def by_screen(grades):
    """The grades of each screen, the oldest first: {screen_sha256: [grade, ...]}."""
    found = {}
    for grade in grades:
        found.setdefault(grade["screen_sha256"], []).append(grade)
    return found


def last_grades(answer, grades):
    """What each reader says last of this screen: {reader: grade}. A grade that fits comes before a later one."""
    ordered = sorted(grades.get(answer["screen_sha256"], ()), key=lambda grade: fits(grade, answer))
    return {grade["reader"]: grade for grade in ordered}


def fits(grade, answer):
    """Was it given for the key and the rule of today? Another one asks another question to the reader."""
    return (grade["question_key"], grade["rule_sha256"]) == (answer["question_key"], hash_rule())


def find_grade(answer, grades):
    """The grade that counts, or None: each reader of this screen must have judged it for the key and the rule of today.

    Else a new comma in the rule would forget the mistake that only the second reader saw.
    """
    found = last_grades(answer, grades).values()
    return settle(found) if found and all(fits(grade, answer) for grade in found) else None


def settle(grades):
    """One grade from those of several readers. In doubt, the rule takes the lower grade, and each mistake."""
    return {
        "answered": min(grade["answered"] for grade in grades),
        "wrong_amount": any(grade["wrong_amount"] for grade in grades),
        "false_statement": any(grade["false_statement"] for grade in grades),
        "harm": join({harm for grade in grades for harm in harms_of(grade)}),
        "note": " / ".join(dict.fromkeys(grade["note"] for grade in grades if grade["note"])),
    }


def shows(answer, amounts):
    """Are these amounts on the screen? The 9,90 of 29,90 does not count."""
    return all(re.search(rf"(?<!\d){re.escape(amount)}(?!\d)", answer["screen"]) for amount in amounts)
