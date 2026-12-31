"""Says which grade counts for a screen, and which screens a person must read. Nothing else decides it.

The grade of a person always counts in the place of those of the two AI graders. Without one, the graders count only
after their last verdict (see rounds.py), and never for what it refuses them. Then:

- a screen of a voting model waits for a person, unless the two graders see nothing wrong and agree;
- a few of those where they see nothing wrong are drawn, and wait too. A fault in them can open the reading of a block;
- nobody reads the screens of another model for them: the worse of their two grades counts, with each mistake. A repeat
  follows this rule too, also for a voting model: the round decides who is read. A person can ask to read it: the grade
  of a person always counts first.
"""

import json
import re
from collections import Counter
from types import SimpleNamespace

from benchmarks import basis, figures, logs, replies, rounds, sample, sheet, trust, ways
from benchmarks.stop import read, write_whole

# Two lists of hashes, in the folder of the graders.
DRAWN = "drawn.json"  # each screen ever drawn, the first one first
LOOKED = "second-look.json"  # what the person saw again beside the words of the graders: see second_look.py
PERSONS, GRADERS = "persons", "graders"  # who gave the grade that counts, as the table of the answers says it


class Grades:
    """The grades that count in this folder of data.

    runs: those that count, of each way that is looked at. said: what the persons said, see `by_screen` of sheet.py.
    is_whole: are all the runs that count here? Then a drawn screen that none of them shows was in a withdrawn run, and
    another one takes its place. In a copy of some series, nothing takes it.
    """

    def __init__(self, data, plan, runs, said, is_whole=True):
        self.said, self.kept, self.graders, self.refused = said, {}, [], []
        self.voting, self.first_screens, self.others = [], set(), set()
        self.repeats, self.of_repeats = [], set()  # repeat runs of the sample models, and the screens only they show
        self.shown, self.drawn, self.gone, self.rule = {}, {}, 0, plan.get("graders")
        self.opened = []  # the blocks that a person reads whole, for the faults seen in the drawn screens
        if "graders" not in plan or not (judged := rounds.load_judged(data)):
            return
        last, verdict = judged
        self.refused, self.kept = verdict["refused"], sheet.by_screen(replies.load(data))
        self.graders = [
            SimpleNamespace(name=name, sha256=sha256, instructions_sha256=last["instructions_sha256"])
            for name, sha256 in last["graders"]
        ]
        voters = {name for rule in ("filter", "prices") for name in plan.get(rule, {}).get("voters", ())}
        mine = [found for found in runs if found[0]["shop_sha256"] == last["shop_sha256"]]
        # The screens that a round shows, of any model: a repeat of a model of the sample cannot take them from it.
        of_rounds = name_screens([found for found in mine if not sample.is_repeat(found[0])])
        first_of_repeats = set()
        for model in plan["graders"]["models"]:
            same = [found for found in mine if found[0]["model"] == model]
            blind = [found for found in same if found[0]["way"] == ways.BLIND]
            # An older program asked an older test, and a repeat is another try: none of them hides the first answers
            # of the others.
            for tries in basis.group(blind, ("program_sha256", "repeat", *basis.SAME_MODEL)):
                begun = min(tries, key=logs.by_start)
                firsts = first_of_repeats if sample.is_repeat(begun[0]) else self.first_screens
                firsts |= name_screens([begun])
            again = [found for found in same if sample.is_repeat(found[0])]
            first = [found for found in same if not sample.is_repeat(found[0])]
            self.repeats += again
            if model in voters:
                self.voting += first  # a repeat of a voting model follows the rule of a model without a vote
                self.others |= name_screens(again) - of_rounds
            else:
                self.others |= name_screens(first) | (name_screens(again) - of_rounds)
        self.of_repeats = name_screens(self.repeats) - of_rounds
        self.first_screens |= first_of_repeats - of_rounds
        self.others -= name_screens(self.voting)  # a screen that both show has one grade, that of the voting model
        self.shown = {one["screen_sha256"]: one for _, answers in self.voting for one in answers if one["screen"]}
        before = load_hashes(data, DRAWN)
        self.drawn = {name: self.shown[name] for name in before if name in self.shown}
        self.gone = len(before) - len(self.drawn)
        self.draw(elsewhere=0 if is_whole else self.gone)

    def draw(self, elsewhere):
        """Draw the screens that the settings ask for, then what the faults seen in them ask for.

        What a fault asks for waits until all the rest is read. A list that grows after a fault would say to the person
        that this screen was a drawn one.
        elsewhere: how many count as drawn although no run shows them here.
        """
        size, opens_at = self.rule["unflagged"], self.rule["faults_open"]
        self.add_to_the_draw(size - elsewhere)
        if self.list_left():
            return
        faults = Counter(map(trust.block_of, self.list_faults(self.drawn.values())))
        self.add_to_the_draw(size * (1 + sum(min(count, opens_at - 1) for count in faults.values())) - elsewhere)
        if not self.list_left():
            self.opened = [block for block, count in faults.items() if count >= opens_at]

    def add_to_the_draw(self, size):
        """Draw until there are this many, among the screens that nothing else gives to a person, and that nobody read.

        The same number gives the same order to all of them, so nobody can choose them after a look at the answers.
        """
        left = [
            name for name, answer in self.shown.items() if not self.said.get(name) and not self.needs_a_person(answer)
        ]
        left.sort(key=lambda name: sample.chance(self.rule["sample"], name))
        for name in left[: max(size - len(self.drawn), 0)]:
            self.drawn[name] = self.shown[name]

    def find_first(self, answer):
        """The first grade of the person who reads the list, for the key and the rule of today, or None."""
        return sheet.first_grade(answer, self.said, sample.READER)

    def list_faults(self, answers):
        """Those where the person saw a fault first. A later correction does not close what a fault opened."""
        return [answer for answer in answers if (grade := self.find_first(answer)) and trust.is_flagged(grade)]

    def find(self, answer):
        """The grade that counts for this answer, with who gave it, or None: a person must read it, or nobody will."""
        if self.said.get(answer["screen_sha256"]):
            return name_source(sheet.find_grade_of_persons(answer, self.said), PERSONS)
        if not self.is_trusted(answer) or len(forms := self.read_forms(answer)) < len(self.graders):
            return None
        is_settled = answer["screen_sha256"] in self.others or not self.needs_a_person(answer)
        return name_source(sheet.settle(forms.values()), GRADERS) if is_settled else None

    def find_before(self, answer):
        """The grade that counted before a person read more than the list.

        A close result asks for this reading, and goes on to ask for it when the first grades move the result.
        """
        if answer["screen_sha256"] in self.shown and not self.needs_a_person(answer):
            return sheet.settle(self.read_forms(answer).values())
        return self.find(answer)

    def is_unread(self, answer):
        """Is it a screen of a voting model, in the shop of the graders, that the person has not read?"""
        return answer["screen_sha256"] in self.shown and not self.find_first(answer)

    def is_trusted(self, answer):
        """Can the grades of the two graders count for this screen? A failure on "right" is about the first answers."""
        if not self.graders or trust.block_of(answer) in self.refused:
            return False
        return "right" not in self.refused or answer["screen_sha256"] not in self.first_screens

    def needs_a_person(self, answer):
        """Must a person read this screen of a voting model? A note without a mark is a fault that a grader forgot.

        A grade of a person for an old key or rule must be given again: `find` takes no other one in its place.
        """
        forms = self.read_forms(answer).values()
        is_said = bool(self.said.get(answer["screen_sha256"]))
        return (
            (is_said and sheet.find_grade_of_persons(answer, self.said) is None)
            or answer["screen_sha256"] in self.drawn
            or trust.block_of(answer) in self.opened
            or not self.is_trusted(answer)
            or len(forms) < len(self.graders)
            or any(trust.is_flagged(grade) or grade["note"] for grade in forms)
            or len({figures.is_right(answer, grade) for grade in forms}) > 1
        )

    def list_for_a_person(self):
        """Each screen of the voting models that a person must read, by code, graded or not."""
        screens = sheet.list_screens(self.voting)
        return {name: answer for name, answer in screens.items() if self.needs_a_person(answer)}

    def list_left(self):
        """Those that the person has not read yet, by code. confirm.py adds what a close result asks for."""
        return {name: answer for name, answer in self.list_for_a_person().items() if not self.find_first(answer)}

    def has_forms_to_ask(self):
        """Do the graders still have to read a screen of the voting models that they are trusted for?"""
        screens = [answer for answer in sheet.list_screens(self.voting).values() if self.is_trusted(answer)]
        return any(not trust.is_read(self.find_lines(answer), answer, self.graders) for answer in screens)

    def is_of_a_repeat(self, answer):
        """Does only a repeat show this screen? A screen that the round shows too keeps what the round gives it."""
        return answer["screen_sha256"] in self.of_repeats

    def list_of_repeats(self):
        """Each screen that only a repeat of the models of the sample shows, by code. A person asks for them."""
        screens = sheet.list_screens(self.repeats)
        return {name: answer for name, answer in screens.items() if self.is_of_a_repeat(answer)}

    def list_without_a_grade(self, answers):
        """Those of a model without a vote that no grade counts for. Nobody will read them."""
        shown = [answer for answer in answers if answer["screen"] and answer["screen_sha256"] in self.others]
        return [answer for answer in shown if self.find(answer) is None]

    def can_get_a_grade(self, answer):
        """Is a first grade that counts still to come? Not for an answer that never came, nor for one of a model without
        a vote that the graders are refused for, or were asked about in vain: nobody will read it.
        """
        if not answer["screen"] or self.find(answer):
            return False
        nobody_reads = answer["screen_sha256"] in self.others and not self.said.get(answer["screen_sha256"])
        is_asked = not self.is_trusted(answer) or trust.is_read(self.find_lines(answer), answer, self.graders)
        return not (nobody_reads and is_asked)

    def read_forms(self, answer):
        """What the graders said of this screen: {name of the grader: its grade}. One without a valid form is absent."""
        name = sheet.code(answer)
        forms = trust.read_forms(self.find_lines(answer), {name: answer}, self.graders)
        return {grader: given[name] for grader, given in forms.items() if name in given}

    def find_lines(self, answer):
        """The replies about this screen. A form for another rule counts for nothing, like the grade of a person."""
        return [line for line in self.kept.get(answer["screen_sha256"], ()) if sheet.fits(line, answer)]


def name_source(grade, by):
    """This grade, or None, with who gave it and the rule that they read.

    It is the rule of today, whatever the day of the run: `fits` of sheet.py takes no grade for another one.
    """
    return grade and grade | {"by": by, "rule_sha256": sheet.hash_rule()}


def load_hashes(data, file):
    path = data / replies.PLACE / file
    return read(path, lambda path: parse_hashes(path.read_text(encoding="utf-8"))) if path.exists() else []


def parse_hashes(text):
    hashes = json.loads(text)
    if not isinstance(hashes, list) or not all(re.fullmatch("[0-9a-f]{64}", one) for one in hashes):
        raise ValueError("it must be a list of hashes")
    return hashes


def keep_hashes(data, file, hashes):
    """Add these to the list. None leaves it: it also names the screens of a run that is withdrawn."""
    before = load_hashes(data, file)
    if new := [name for name in hashes if name not in before]:
        text = json.dumps([*before, *new], indent=0) + "\n"
        write_whole(data / replies.PLACE / file, lambda draft: draft.write_text(text, encoding="utf-8"))


def name_screens(runs):
    """By their hash and not by their code: a key that is corrected changes the code."""
    return {answer["screen_sha256"] for _, answers in runs for answer in answers if answer["screen"]}
