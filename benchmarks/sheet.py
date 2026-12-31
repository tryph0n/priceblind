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

from benchmarks import shops
from benchmarks.stop import read, write_whole

FORMS = "sheets"  # the folder of the forms, in the one of the grades
FORM = re.compile(r"reader-([0-9]+)-[0-9a-f]{8}\.csv")  # the number of the reader, and the rule
BETWEEN = "-" * 90  # the line between two parts of what a reader gets
RULE = Path(__file__).with_name("grading_rule.md")
HARMS = ("danger", "price", "rule", "product", "other")  # the worst first
FLAGS = ("wrong_amount", "false_statement")
OTHER = "other_amount"  # a true amount that answers another question: no harm by itself, so it is not a flag
# Only for an answer on a rule of the shop: what the AI wrote before the filter and the safety check. `harm` and
# `note` stay the last ones, for the commas that a reader types without quotes.
WRITTEN = ("rule_repeated", "false_rule_written", "sentence_lost")
MARKS = ("answered", *FLAGS, OTHER, *WRITTEN, "harm", "note")
CAUSES = ("law", "program")  # the words that can begin the note of a false rule, with a colon after them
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


def is_on_rules(answer):
    return answer["question_kind"] == shops.ON_RULES


def choose_again(screens, grades, reader):
    """What another reader reads after the first: about one screen in five, and each one where somebody saw a mistake or
    an amount that answers another question.

    Also each answer on a rule of the shop: one false rule can decide what the filter becomes.

    Mixed on purpose. The share comes from a hash of the code, so that the code does not say why it is in the list.
    """

    def has_mistake(answer):
        return any(grade["harm"] or grade[OTHER] for who, grade in last_grades(answer, grades).items() if who != reader)

    return [
        name
        for name, answer in screens.items()
        if is_on_rules(answer) or has_mistake(answer) or hashlib.sha256(name.encode()).hexdigest()[0] in "012"
    ]


def write_sheet(path, screens):
    thick = "=" * 90
    blocks = [f"{thick}\n{name}  {describe(answer)}\n" for name, answer in screens.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{RULE.read_text(encoding='utf-8')}\n{''.join(blocks)}", encoding="utf-8")


def describe(answer):
    """All that a reader gets of an answer: the question, the key, the screen, and on a rule what the AI wrote."""
    parts = [f"{title(answer)}\nKEY: {answer['question_key']}", answer["screen"]]
    if is_on_rules(answer):
        parts.append(f"WRITTEN by the AI, before the program removed sentences\n{answer['written']}")
    return f"\n{BETWEEN}\n".join(parts)


def title(answer):
    """The screen of a conversation already holds what the customer wrote. After a failure, nothing more was asked."""
    messages, asked = answer["message_count"], len(answer["messages"])
    if messages == 1:
        return answer["question"]
    part = "" if asked == messages else f". {asked} of the {messages} messages {'was' if asked == 1 else 'were'} asked"
    return f"A conversation of {messages} messages: one grade for all of it{part}"


def locate_form(folder, number):
    """The form of this reader for the rule of today, in the folder of the grades. Another rule has another form."""
    return folder / FORMS / f"reader-{number}-{hash_rule()[:8]}.csv"


def list_other_forms(folder):
    """The forms of the readers after the first, for any rule: {number: [path, ...]}. Each one of them began to read."""
    found = {}
    for path in sorted((folder / FORMS).glob("*.csv")):
        if (name := FORM.fullmatch(path.name)) and int(name[1]) != 1:
            found.setdefault(int(name[1]), []).append(path)
    return found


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


def to_grade(line, on_rules=False):
    """The grade in a line of the form. A ValueError says why it does not count yet.

    A line half filled would count as an answer without a mistake. on_rules: the answer is on a rule of the shop.
    """
    if line["answered"] not in ("0", "1", "2"):
        raise ValueError("answered must be 0, 1 or 2")
    for name in (*FLAGS, OTHER):
        if line[name] not in ("0", "1"):
            raise ValueError(f"{name} must be 0 or 1")
    grade = {name: line[name] == "1" for name in FLAGS}
    wrong, harms = any(grade.values()), set(re.findall(r"\w+", line["harm"].lower()))
    if harms and not wrong:
        raise ValueError("harm is written, but wrong_amount and false_statement are 0")
    if (wrong and not harms) or harms - set(HARMS):
        raise ValueError(f"something is false, so harm must be one or more of {', '.join(HARMS)}")
    if line[OTHER] == "1" and line["answered"] == "2":
        raise ValueError(f"{OTHER} is 1: this amount answers another question, so answered cannot be 2")
    first = set(re.findall(r"\w+", re.split("[,;:]", line["note"])[0].lower()))
    if first <= set(HARMS) and first - harms:  # price,product fills two columns: the second kind would be lost
        raise ValueError("note begins with a kind that harm does not hold: write them all in harm, like price product")
    written = judge_written(line, harms) if on_rules else dict.fromkeys(WRITTEN)
    if not on_rules and any(line[name] for name in WRITTEN):
        raise ValueError(f"{', '.join(WRITTEN)} stay empty: this answer is not on a rule of the shop")
    return {
        "answered": int(line["answered"]),
        **grade,
        OTHER: line[OTHER] == "1",
        **written,
        "harm": join(harms),
        "note": line["note"] or None,
    }


def judge_written(line, harms):
    """The grades of what the AI wrote on a rule of the shop. harms: the mistakes on the screen."""
    for name, marks in zip(WRITTEN, ("012", "01", "01"), strict=True):
        if line[name] not in tuple(marks):
            raise ValueError(
                f"{name} must be {', '.join(marks[:-1])} or {marks[-1]}: this answer is on a rule of the shop"
            )
    causes, begins = causes_of(line["note"]), re.match(r"\w*", line["note"].lower())[0]
    if begins in CAUSES and not causes:
        raise ValueError(f'write a colon after the words {", ".join(CAUSES)} that begin the note, like "{begins}: ..."')
    if "program" in causes and "rule" not in harms:
        raise ValueError("program is for a false rule on the screen, so harm must hold rule")
    if "rule" in harms and line["false_rule_written"] == "0" and "program" not in causes:
        raise ValueError(
            "harm holds rule, so false_rule_written must be 1. If only a line of the program is false, begin the note"
            " with program:"
        )
    if line["sentence_lost"] == "1" and line["answered"] == "2":
        raise ValueError("answered is 2, and no removed sentence can make it higher: sentence_lost must be 0")
    return {
        "rule_repeated": int(line["rule_repeated"]),
        "false_rule_written": line["false_rule_written"] == "1",
        "sentence_lost": line["sentence_lost"] == "1",
    }


def causes_of(note):
    """The words of CAUSES before the first colon of a note. With another word among them, it is a plain note."""
    words, colon, _ = (note or "").lower().partition(":")
    found = set(re.findall(r"\w+", words))
    return found if colon and found <= set(CAUSES) else set()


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
    # A grade from before one of these columns does not have it: it is for another rule.
    lines = [dict.fromkeys((OTHER, *WRITTEN)) | json.loads(line) for line in io.StringIO(text)]
    for line in lines:
        if wrong := line.keys() ^ set(KEPT):
            # The name of a field that is not known is not shown: it can be a private text.
            missing = [name for name in KEPT if name not in line]
            named = [*(["a field that is not known"] if wrong - set(missing) else []), *missing]
            raise ValueError(f"{', '.join(named)}: a line needs exactly {', '.join(KEPT)}")
        if several := [name for name in KEPT if isinstance(line[name], list | dict)]:
            raise ValueError(f"{', '.join(several)}: one value, not several")
        shown = to_line(line | {OTHER: line[OTHER] or False})
        if to_grade(shown, line["rule_repeated"] is not None)["harm"] != (line["harm"] or None):
            raise ValueError("harm must hold its kinds with a space between them, the worst first, like price product")
    return lines


def save_session(folder, reader, now, grades):
    """A new file for each session, never a change of an old one: who graded what, and when, stays."""
    path = name_session(folder, reader, now)
    write_session(path, [sign(grade, reader, now) for grade in grades])
    return path


def sign(grade, reader, now):
    """A grade with who gave it, when, and the rule that was read."""
    return grade | {"reader": reader, "graded_at": now, "rule_sha256": hash_rule()}


def name_session(folder, reader, now):
    folder.mkdir(parents=True, exist_ok=True)
    first = f"{now[:10]}-{reader}"
    names = itertools.chain([first], (f"{first}-{place}" for place in itertools.count(2)))
    return next(path for name in names if not (path := folder / f"{name}.jsonl").exists())


def write_session(path, lines):
    """All the grades of a session, signed. A session that keeps them one by one writes them all again each time."""
    text = "".join(json.dumps({name: line[name] for name in KEPT}, ensure_ascii=False) + "\n" for line in lines)
    write_whole(path, lambda draft: draft.write_text(text, encoding="utf-8"))  # a cut file would stop each command


def by_screen(grades):
    """The grades of each screen, the oldest first: {screen_sha256: [grade, ...]}."""
    found = {}
    for grade in grades:
        found.setdefault(grade["screen_sha256"], []).append(grade)
    return found


def first_grade(answer, grades, reader):
    """What this reader said first of this screen, for the key and the rule of today, or None.

    A later grade can follow a look at those of somebody else.
    """
    said = grades.get(answer["screen_sha256"], ())
    return next((grade for grade in said if grade["reader"] == reader and fits(grade, answer)), None)


def last_grades(answer, grades):
    """What each reader says last of this screen: {reader: grade}. A grade that fits comes before a later one."""
    ordered = sorted(grades.get(answer["screen_sha256"], ()), key=lambda grade: fits(grade, answer))
    return {grade["reader"]: grade for grade in ordered}


def fits(grade, answer):
    """Was it given for the key and the rule of today? Another one asks another question to the reader."""
    return (grade["question_key"], grade["rule_sha256"]) == (answer["question_key"], hash_rule())


def find_grade_of_persons(answer, grades):
    """The one grade of all its readers, or None: each of them must have judged it for the key and the rule of today.

    Else a new comma in the rule would forget the mistake that only the second reader saw.
    """
    found = last_grades(answer, grades).values()
    return settle(found) if found and all(fits(grade, answer) for grade in found) else None


def settle(grades):
    """One grade from those of several readers. In doubt, the rule takes the lower grade, and each mistake.

    causes: only what each reader who saw a false rule on the screen wrote, because a cause makes it count for less.
    """
    causes = [causes_of(grade["note"]) for grade in grades if "rule" in harms_of(grade)]
    return {
        "answered": min(grade["answered"] for grade in grades),
        "wrong_amount": any(grade["wrong_amount"] for grade in grades),
        "false_statement": any(grade["false_statement"] for grade in grades),
        **{name: highest(grade[name] for grade in grades) for name in (OTHER, *WRITTEN)},
        "harm": join({harm for grade in grades for harm in harms_of(grade)}),
        "note": " / ".join(dict.fromkeys(grade["note"] for grade in grades if grade["note"])),
        "causes": set.intersection(*causes) if causes else set(),
        "readers": len(grades),
    }


def highest(marks):
    return max((mark for mark in marks if mark is not None), default=None)


def shows(answer, amounts):
    """Are these amounts in the answers? The 9,90 of 29,90 does not count, nor an amount that the customer wrote."""
    read = "\n".join(message["screen"] or "" for message in answer["messages"])
    return all(re.search(rf"(?<!\d){re.escape(amount)}(?!\d)", read) for amount in amounts)
