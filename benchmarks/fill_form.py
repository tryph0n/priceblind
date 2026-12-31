"""Puts the grades that a person copied from the page into the form of a reader. Guide: benchmarks/README.md

uv run --group bench python -m benchmarks.fill_form SERIES TEXT --reader 1
uv run --group bench python -m benchmarks.fill_form SERIES - --reader 1      # the text comes from the keyboard

The text is French, one answer per line, as the page gives it. Nothing is written before the whole text is checked.
Limit: a deleted line that has a remark and no grade is not seen, and its remark is lost. The text counts only the lines
that have a grade, and its line à_noter lists that answer like one that nobody opened.
No message here names a model, a cost, a grade of an AI or a count of right answers: the person who reads it grades.
"""

import argparse
import itertools
import json
import re
import shlex
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import NamedTuple

from benchmarks import grading_set, logs, sheet, shops
from benchmarks.stop import Stop, read, reader_number, whole_path

FIRST_LINE = "Notes priceblind, format 1"
SECOND_LINE = re.compile(r"lot=([0-9a-f]{8}) règle=([0-9a-f]{8}) notées=([0-9]+) total=([1-9][0-9]*)")
ANSWER_LINE = re.compile(r"([1-9][0-9]*) (\S+) (\S+)((?: .*)?)")
PAIR = re.compile(r' ([^\s="]+)=("(?:[^"\\]|\\.)*"|[^\s"=]+)')
NUMBERS = re.compile(r"[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*")
LEFT, BEGUN, END = "à_noter", "à_finir", "fin"

ANSWERED = {"complète": "2", "partielle": "1", "ratée": "0"}
KINDS = {"danger": "danger", "prix": "price", "règle": "rule", "produit": "product", "autre": "other"}
CAUSES = {"loi": "law", "programme": "program"}
KEPT = {"gardée": "2", "retirée": "1", "aucune": "0"}
YES_NO = {"oui": "1", "non": "0"}
YES = {"oui": "1"}
NO_MISTAKE = "aucune"
TEXTS = ("preuve", "note", "question")
# The words of a line that has a grade, and of a line that has none, with what each one may be.
WORDS = {
    "erreurs": None,
    "prix_d_autre_chose": YES,
    "cause": None,
    "doute": YES,
    "règle_vraie": KEPT,
    "règle_fausse": YES_NO,
    "phrase_perdue": YES_NO,
    **dict.fromkeys(TEXTS),
}
WORDS_OF_RULE = ("règle_vraie", "règle_fausse", "phrase_perdue")
WORDS_WITHOUT_GRADE = ("doute", "note", "question")
UNCHANGED = "The form was not changed"


class Entry(NamedTuple):
    """at: the line of the text. words: {word: value}, the strings of TEXTS decoded."""

    at: int
    number: int
    code: str
    grade: str
    words: dict


class Notes(NamedTuple):
    """left: the numbers that the text lists in à_noter."""

    lot: str
    rule: str
    total: int
    entries: list[Entry]
    left: set


def main():
    given = read_command()
    try:
        if given.text is None:
            print(
                "Paste the text, then press Ctrl+D. A file is safer: a terminal cuts a line at 4,095 bytes",
                file=sys.stderr,
            )
        notes = read_text(read("-" if given.text is None else given.text, read_file))
        found = grading_set.make_set(grading_set.read_runs(given.runs, given.series))
        if outside := sorted({one.shop_id for one in found.answers if not (shops.HERE / one.shop_id).exists()}):
            raise Stop(f"Only the shops of this repository can be filled in: {', '.join(outside)} is not one")
        new = fill(notes, found)
        form = sheet.locate_form(given.grades, given.reader)
        lines, sign = sheet.read_form(form)
        change = compare(notes, found, new, lines)
        backup = write(form, lines | new, sign, keep=bool(change.changed))
    except Stop as problem:
        raise SystemExit(f"{problem}\n{UNCHANGED}") from None
    counts = f"{len(change.added)} new, {len(change.same)} the same, {len(change.changed)} changed"
    print(f"{len(new)} answers put in {form}: {counts}")
    if change.changed:
        print(f"Changed: {numbers(change.changed)}. The former form is kept in {backup}")
    if change.kept:
        print(f"The text says not graded, and the form keeps a grade for: {numbers(change.kept)}")
    if left := len(notes.entries) - len(new):
        print(f"{left} answers of the text have no whole grade: the form keeps what it has for them")
    for entry in notes.entries:
        what = f"{entry.number} ({entry.code})"
        if "question" in entry.words:
            print(f"Remark on the question of {what}: {flatten(entry.words['question'])}")
        if entry.grade == LEFT and "note" in entry.words:
            print(f"Remark on {what}, which has no grade: {flatten(entry.words['note'])}")
        if entry.grade == LEFT and "doute" in entry.words:
            print(f"Doubt on {what}, which has no grade")
    print_next_command(given, found)


class Change(NamedTuple):
    """The numbers of the lines of the text that are new in the form, the same, or change a grade that it has.

    kept: those that the text lists as not graded, and for which the form has a grade.
    """

    added: list
    same: list
    changed: list
    kept: list


def compare(notes, found, new, lines):
    """What the text does to the grades that the form already holds. An empty line is no grade."""
    number_of = {entry.code: entry.number for entry in notes.entries}

    def has(code):
        return any(lines.get(code, {}).values())

    kinds = {"added": [], "same": [], "changed": []}
    for code, line in new.items():
        kinds["added" if not has(code) else "same" if lines[code] == line else "changed"].append(number_of[code])
    kept = [number for number in sorted(notes.left) if has(found.answers[number - 1].code)]
    return Change(**kinds, kept=kept)


def numbers(some):
    return ", ".join(map(str, sorted(some)))


def write(form, lines, sign, keep):
    """Put the form in place. With keep, a copy of the former one first, under a name that no command reads as a form.

    Returns the path of the copy, or None.
    """
    try:
        form.parent.mkdir(parents=True, exist_ok=True)
        backup = None
        if keep:
            backup = next(
                path for n in itertools.count(1) if not (path := form.with_name(f"{form.name}.before-{n}")).exists()
            )
            shutil.copy2(form, backup)
        sheet.write_form(form, lines, sign)
    except OSError as problem:
        raise Stop(f"{form} cannot be written ({type(problem).__name__}: {problem})") from None
    return backup


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.fill_form", description=__doc__.partition("\n")[0])
    parser.add_argument("series", help="the name given to benchmarks.run")
    parser.add_argument("text", type=whole_path_or_dash, help="the file of the text, or - for the keyboard")
    parser.add_argument("--reader", type=reader_number, metavar="N", required=True, help="whose form it fills")
    parser.add_argument("--runs", type=whole_path, default=logs.RUNS, help=f"{logs.RUNS} by default")
    parser.add_argument("--grades", type=whole_path, default=logs.DATA / "grades", help="the one of benchmarks.grade")
    return parser.parse_args()


def whole_path_or_dash(text):
    return None if text == "-" else whole_path(text)


def read_file(path):
    """The text of a file, or of the keyboard when the path is `-`. Not UTF-8, or empty: a Stop, by `read`."""
    raw = sys.stdin.buffer.read() if path == "-" else path.read_bytes()
    return raw.decode("utf-8-sig")  # a phone or Windows can put a byte order mark first


def read_text(text):
    """What a text says, or a Stop with the number of the first line that is not the format."""
    lines = [normalize(line.rstrip(" \t")) for line in re.split(r"\r?\n", text)]
    while lines and lines[-1] == "":  # the last line break can be missing, or there can be more than one
        lines.pop()
    if lines[:1] != [FIRST_LINE]:
        raise Stop(f'Line 1 must be "{FIRST_LINE}": is this a text copied from the page of the grades?')
    if len(lines) < 2 or not (head := SECOND_LINE.fullmatch(lines[1])):
        raise Stop("Line 2 must be like: lot=5c1e09ab règle=3fa92b10 notées=2 total=100")
    lot, rule, graded, total = head[1], head[2], int(head[3]), int(head[4])
    entries, at = [], 3
    while at <= len(lines) and re.match("[0-9]", lines[at - 1]):
        entries.append(read_entry(at, lines[at - 1], total))
        at += 1
    tail = read_tail(at, lines[at - 1 :], total)
    for index, entry in enumerate(entries):
        if entry.number in {before.number for before in entries[:index]}:
            raise Stop(f"{locate(entry)}: the number {entry.number} comes twice")
    given = [entry for entry in entries if entry.grade != LEFT]
    if len(given) != graded:
        raise Stop(f"The text says notées={graded} and holds {len(given)} graded lines: it was cut or changed")
    if not tail[BEGUN] <= tail[LEFT] or tail[LEFT] != set(range(1, total + 1)) - {entry.number for entry in given}:
        raise Stop(f"Line {at + 1}: {LEFT} must hold the numbers that have no whole grade, and {BEGUN} some of them")
    if tail[END] != graded:
        raise Stop(f"Line {at + 2}: {END} says {tail[END]} and notées says {graded}: the text was cut")
    return Notes(lot, rule, total, entries, tail[LEFT])


def normalize(line):
    """NFC for the words of a line: a keyboard of a phone can give `é` as two signs. The strings are not changed."""
    parts = re.split(r'("(?:[^"\\]|\\.)*")', line)
    return "".join(part if place % 2 else unicodedata.normalize("NFC", part) for place, part in enumerate(parts))


def read_tail(at, lines, total):
    """The three last lines, {BEGUN: set, LEFT: set, END: int}. Nothing may follow them."""
    found = {}
    for place, word in enumerate((BEGUN, LEFT, END)):
        if place >= len(lines):
            raise Stop(f"The text ends before the line {word}: it was cut. Copy it again")
        text = lines[place]
        if word == END:
            if not re.fullmatch(f"{END} [0-9]+", text):
                raise Stop(f"Line {at + place}: must be {END} and a number")
            found[END] = int(text.split()[1])
        else:
            if not re.fullmatch(f"{word}( {NUMBERS.pattern})?", text):
                raise Stop(f"Line {at + place}: must be {word}, then numbers like 2-35,37")
            found[word] = read_numbers(at + place, text.partition(" ")[2], total)
    if len(lines) > 3:
        raise Stop(f"Line {at + 3}: nothing may follow the line {END}")
    return found


def read_numbers(at, text, total):
    """The numbers of a list like 2-35,37-100."""
    found = set()
    for part in filter(None, text.split(",")):
        first, _, last = part.partition("-")
        span = set(range(int(first), int(last or first) + 1))
        if not span or max(span) > total or min(span) < 1 or span & found:
            raise Stop(f"Line {at}: {part} is not between 1 and {total}, or comes twice")
        found |= span
    return found


def read_entry(at, text, total):
    """One line of an answer. The meaning of its words, and the set, are checked later."""
    found = ANSWER_LINE.fullmatch(text)
    if not found:
        raise Stop(f"Line {at}: an answer is a number, its code, a grade, then words like erreurs=aucune")
    number, code, grade, rest = int(found[1]), found[2], found[3], found[4]
    where = label(at, number, code)
    if grade not in (*ANSWERED, LEFT):
        raise Stop(f"{where}: the grade must be {', '.join(ANSWERED)} or {LEFT}")
    if number > total:
        raise Stop(f"{where}: the number {number} is more than the total {total}")
    words, place = {}, 0
    while place < len(rest):
        pair = PAIR.match(rest, place)
        if not pair:
            raise Stop(f"{where}: cannot read the words after {rest[:place].strip()[-30:] or code}")
        check_word(where, grade, pair[1], words)
        words[pair[1]] = read_value(where, pair[1], pair[2])
        place = pair.end()
    if grade != LEFT and "erreurs" not in words:
        raise Stop(f"{where}: erreurs is missing: erreurs=aucune, or the kinds joined by +")
    return Entry(at, number, code, grade, words)


def label(at, number, code):
    """Where a refusal is: the line of the text, and the answer that it grades."""
    return f"Line {at} (answer {number}, {code})"


def check_word(where, grade, word, words):
    allowed = WORDS_WITHOUT_GRADE if grade == LEFT else WORDS
    if word not in allowed:
        raise Stop(f"{where}: the word {word} is not known{' here' if word in WORDS else ''}")
    if word in words:
        raise Stop(f"{where}: the word {word} comes twice")


def read_value(where, word, text):
    """The value of a word. Those of TEXTS are strings in double quotes, with the escapes of JSON."""
    if word in TEXTS:
        try:
            value = json.loads(text)
        except ValueError:
            value = None
        if not isinstance(value, str):
            raise Stop(f'{where}: {word} must be a text between double quotes, like {word}="..."')
        if "\x00" in value:
            raise Stop(f"{where}: {word} holds a NUL sign (\\u0000), which no text of the page holds")
        if value.encode("utf-8", "replace").decode() != value:
            raise Stop(f"{where}: {word} holds half of a sign (a lone surrogate, like \\ud83d): copy the text again")
        return value
    if text.startswith('"'):
        raise Stop(f"{where}: {word} is not a text: no double quotes")
    names = {"erreurs": KINDS, "cause": CAUSES}.get(word, WORDS[word])
    parts = text.split("+") if word in ("erreurs", "cause") else [text]
    if word == "erreurs" and text == NO_MISTAKE:
        parts = []
    if not set(parts) <= set(names) or len(set(parts)) < len(parts):
        raise Stop(f"{where}: {word}={text} is not known")
    return text


def fill(notes, found):
    """The new lines of the form, {code: line}, for the graded lines of the text. A Stop names the first one refused."""
    if (notes.lot, notes.rule) != (found.code, found.rule):
        raise Stop(
            f"This text is for the set {notes.lot} and the rule {notes.rule}; this series has the set {found.code}"
            f" and the rule {found.rule}. Was the text made before a new answer, a new key or a new grading_rule.md?"
        )
    if notes.total != len(found.answers):
        raise Stop(f"The text says total={notes.total}, and the series has {len(found.answers)} answers")
    new = {}
    for entry in notes.entries:
        answer = found.answers[entry.number - 1]
        if entry.code != answer.code:
            where = next((one.number for one in found.answers if one.code == entry.code), None)
            raise Stop(
                f"Line {entry.at}: the code {entry.code} of number {entry.number} "
                + (f"is the one of number {where}" if where else "is not in this series")
            )
        if entry.grade != LEFT:
            new[entry.code] = to_line(entry, sheet.is_on_rules(answer.answer))
    return new


def to_line(entry, on_rules):
    """A line of the form, as `sheet.parse_form` gives it. A Stop says what `sheet.to_grade` refuses."""
    words = entry.words
    rule_words = [word for word in WORDS_OF_RULE if word in words]
    if on_rules and len(rule_words) < len(WORDS_OF_RULE):
        raise Stop(f"{locate(entry)}: an answer on a rule of the shop needs {', '.join(WORDS_OF_RULE)}")
    if not on_rules and (rule_words or "cause" in words):
        raise Stop(
            f"{locate(entry)}: this answer is not on a rule of the shop: no {', no '.join(WORDS_OF_RULE)}, no cause"
        )
    if (
        "loi" in words.get("cause", "").split("+")
        and words.get("règle_fausse") == "non"
        and "règle" not in words["erreurs"]
    ):
        raise Stop(
            f"{locate(entry)}: cause=loi is for a false rule, and this answer has none (règle_fausse=non, no règle)"
        )
    kinds = {KINDS[kind] for kind in words["erreurs"].split("+") if kind != NO_MISTAKE}
    line = {
        "answered": ANSWERED[entry.grade],
        "wrong_amount": "1" if "price" in kinds else "0",
        "false_statement": "1" if kinds - {"price"} else "0",
        sheet.OTHER: YES.get(words.get("prix_d_autre_chose"), "0"),
        **{mark: "" for mark in sheet.WRITTEN},
        "harm": sheet.join(kinds) or "",
        "note": write_note(words),
    }
    if on_rules:
        line |= dict(
            zip(
                sheet.WRITTEN,
                (KEPT[words[WORDS_OF_RULE[0]]], *(YES_NO[words[word]] for word in WORDS_OF_RULE[1:])),
                strict=True,
            )
        )
    try:
        sheet.to_grade(line, on_rules)
    except ValueError as problem:
        raise Stop(f"{locate(entry)}: {problem}. {IN_THE_TEXT}") from None
    return line


def locate(entry):
    return label(entry.at, entry.number, entry.code)


IN_THE_TEXT = (
    "In the text: answered 2 is complète, harm is erreurs, rule is règle, other_amount is prix_d_autre_chose,"
    " false_rule_written is règle_fausse, sentence_lost is phrase_perdue, program: is cause=programme"
)


def write_note(words):
    """The note of the form on one line: the causes and a colon, then doubt, proof and remark.

    The note begins with a cause or one of these words, never with the first words of a person: `sheet.to_grade` would
    take a "price" for a kind and "law:" for a cause. A proof is then only text.
    """
    causes = {CAUSES[cause] for cause in words.get("cause", "").split("+") if cause}
    parts = [
        *(["doubt"] if "doute" in words else []),
        *(
            f"{label}: {text}"
            for label, key in (("proof", "preuve"), ("remark", "note"))
            if (text := flatten(words.get(key, "")))
        ),
    ]
    start = f"{' '.join(cause for cause in sheet.CAUSES if cause in causes)}:" if causes else ""
    return f"{start} {', '.join(parts)}".strip()


def flatten(text):
    """One line: the form holds each answer on one, and `sheet.read_form` refuses a whole form for a line break."""
    return " ".join(text.splitlines()).strip()


def print_next_command(given, found):
    """The command that reads the form. It needs the keys that made the codes: those of each shop of this repository."""
    folders = [shops.HERE / name for name in sorted({answer.shop_id for answer in found.answers})]
    words = ["uv", "run", "--group", "bench", "python", "-m", "benchmarks.grade", given.series]
    words += ["--reader", str(given.reader)]
    if folders != [shops.GARDEN]:
        words += ["--shops", *(str(show(folder)) for folder in folders)]
    if given.runs != logs.RUNS:
        words += ["--runs", str(given.runs)]
    if given.grades != logs.DATA / "grades":
        words += ["--grades", str(given.grades)]
    print(f"Then type: {shlex.join(words)}")


def show(path):
    return path.relative_to(Path.cwd()) if path.is_relative_to(Path.cwd()) else path


if __name__ == "__main__":
    main()
