"""Says which grade counts for a screen, and which screens a person must read. Nothing else decides it.

The grade of a person always counts in the place of those of the two AI graders. Without one, the graders count only
after their last verdict (see rounds.py), and never for what it refuses them. Then:

- a screen of a voting model waits for a person, unless the two graders see nothing wrong and agree;
- nobody reads the screens of another model for them: the worse of their two grades counts, with each mistake.
"""

from types import SimpleNamespace

from benchmarks import basis, figures, logs, replies, rounds, sheet, trust, ways


class Grades:
    """The grades that count in this folder of data.

    runs: those that count, of each way that is looked at. said: what the persons said, see `by_screen` of sheet.py.
    """

    def __init__(self, data, plan, runs, said):
        self.said, self.kept, self.graders, self.refused = said, {}, [], []
        self.voting, self.first_screens, self.others = [], set(), set()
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
        for model in plan["graders"]["models"]:
            same = [found for found in mine if found[0]["model"] == model]
            blind = [found for found in same if found[0]["way"] == ways.BLIND]
            # An older program asked an older test: its first run does not hide the first answers of this one.
            for tries in basis.group(blind, ("program_sha256", *basis.SAME_MODEL)):
                self.first_screens |= name_screens([min(tries, key=logs.by_start)])
            if model in voters:
                self.voting += same
            else:
                self.others |= name_screens(same)
        self.others -= name_screens(self.voting)  # a screen that both show has one grade, that of the voting model

    def find(self, answer):
        """The grade that counts for this answer, or None: a person must read it, or nobody will."""
        if self.said.get(answer["screen_sha256"]):
            return sheet.find_grade_of_persons(answer, self.said)
        if not self.is_trusted(answer) or len(forms := self.read_forms(answer)) < len(self.graders):
            return None
        is_settled = answer["screen_sha256"] in self.others or not self.needs_a_person(answer)
        return sheet.settle(forms.values()) if is_settled else None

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
            or not self.is_trusted(answer)
            or len(forms) < len(self.graders)
            or any(trust.is_flagged(grade) or grade["note"] for grade in forms)
            or len({figures.is_right(answer, grade) for grade in forms}) > 1
        )

    def list_for_a_person(self):
        """Each screen of the voting models that a person must read, by code, graded or not."""
        screens = sheet.list_screens(self.voting)
        return {name: answer for name, answer in screens.items() if self.needs_a_person(answer)}

    def has_forms_to_ask(self):
        """Do the graders still have to read a screen of the voting models that they are trusted for?"""
        screens = [answer for answer in sheet.list_screens(self.voting).values() if self.is_trusted(answer)]
        return any(not trust.is_read(self.find_lines(answer), answer, self.graders) for answer in screens)

    def list_without_a_grade(self, answers):
        """Those of a model without a vote that no grade counts for. Nobody will read them."""
        shown = [answer for answer in answers if answer["screen"] and answer["screen_sha256"] in self.others]
        return [answer for answer in shown if self.find(answer) is None]

    def read_forms(self, answer):
        """What the graders said of this screen: {name of the grader: its grade}. One without a valid form is absent."""
        name = sheet.code(answer)
        forms = trust.read_forms(self.find_lines(answer), {name: answer}, self.graders)
        return {grader: given[name] for grader, given in forms.items() if name in given}

    def find_lines(self, answer):
        """The replies about this screen. A form for another rule counts for nothing, like the grade of a person."""
        return [line for line in self.kept.get(answer["screen_sha256"], ()) if sheet.fits(line, answer)]


def name_screens(runs):
    """By their hash and not by their code: a key that is corrected changes the code."""
    return {answer["screen_sha256"] for _, answers in runs for answer in answers if answer["screen"]}
