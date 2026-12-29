"""Says how far to trust the two AI graders, from their forms and from the first grades of a person on the sample.

It counts, and `judge_graders` of advice.py applies the limits, which are the table `graders` of advice.toml. The rounds
of rounds.py say which planted answers and which sample count.
"""

from benchmarks import advice, figures, replies, sheet
from benchmarks.stop import Stop

RULES, OTHERS = "rules", "others"  # the two blocks of planted faults, and the two kinds of screens


def judge(kept, graders, planted, sample, first_grades, rule, is_corrected):
    """The verdict on these two graders: the words of `judge_graders`, with `found`, what `count` gives.

    planted, sample: screens by code. first_grades: those of the person on the sample. Without a sample, it is the
    verdict on the planted answers only. is_corrected: no correction is left.
    """
    screens = planted | sample
    if any(not is_read(kept, answer, graders) for answer in screens.values()):
        raise Stop("No verdict on the graders before they are asked all the planted answers and the sample")
    found = count(planted, sample, first_grades, read_forms(kept, screens, graders))
    return advice.judge_graders(found, rule, is_corrected) | {"found": found}


def count(planted, sample, first_grades, forms):
    """What the limits need, as lists of codes.

    forms: {name of the grader: {code: its grade}}. A screen without a valid form is not there: this grader saw no fault
    in it, gave no false alarm, and is not compared.
    """
    faults = [(name, answer["planted_harm"]) for name, answer in planted.items()]
    faults += [(name, kind) for name in sample for kind in sheet.harms_of(first_grades[name])]
    missed = {RULES: [], OTHERS: []}
    for name, kind in faults:
        if not any(name in given and kind in sheet.harms_of(given[name]) for given in forms.values()):
            missed[block_of_fault(kind)].append(name)
    differ = []
    for name, answer in sample.items():
        said = [figures.is_right(answer, given[name]) for given in forms.values() if name in given]
        if said == [not figures.is_right(answer, first_grades[name])] * 2:
            differ.append(name)
    clean = [name for name in sample if not is_flagged(first_grades[name])]
    flagged = {
        grader: [name for name in clean if name in given and is_flagged(given[name])] for grader, given in forms.items()
    }
    return {"missed": missed, "differ": differ, "flagged": flagged, "clean": len(clean)}


def is_flagged(grade):
    return bool(find_faults(grade))


def find_faults(grade):
    marks = ("other_amount", "false_rule_written", "sentence_lost")
    return {*sheet.harms_of(grade), *(mark for mark in marks if grade[mark])}


def block_of_fault(kind):
    return RULES if kind == "rule" else OTHERS


def block_of(answer):
    """The name that `refused` gives to the kind of this screen."""
    return RULES if sheet.is_on_rules(answer) else OTHERS


def is_all_refused(verdict):
    """Must a person read every screen? Then the graders are not asked anything more."""
    return {RULES, OTHERS} <= set(verdict["refused"])


def read_forms(kept, screens, graders):
    forms = {grader.name: {} for grader in graders}
    for grader in graders:
        for name, answer in screens.items():
            for line in replies.find_tries(kept, answer, grader):
                if line["grade"]:
                    forms[grader.name][name] = line["grade"]
    return forms


def is_read(kept, answer, graders):
    return all(replies.is_settled(replies.find_tries(kept, answer, grader)) for grader in graders)
