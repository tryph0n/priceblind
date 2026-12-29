"""The figures of one model in one shop, from the rows of its runs and the grades of its answers. It only counts.

What each figure means, and how it can mislead: benchmarks/README.md
"""

import statistics
from collections import Counter

from benchmarks import models, sheet

CUT = {"length", "model_length"}  # the words of the providers for an answer that reached its limit of tokens


def count(answers, find_grade, runs):
    """The figures of a model. find_grade: the grade of an answer, or None when nobody has read it yet.

    An answer that never came stays in each figure: it is not right, and its customer waited too. The faults are those
    of questions, not of answers: the runs ask the same questions, so they are not new proofs.
    """
    grades = [find_grade(answer) if answer["screen"] else None for answer in answers]
    first, rights, faults = {}, {}, {harm: set() for harm in sheet.HARMS}
    for answer, grade in sorted(zip(answers, grades, strict=True), key=lambda pair: asked_at(pair[0])):
        question = answer["question_id"]
        first.setdefault(question, (answer, grade))
        rights[question] = rights.get(question, 0) + is_right(answer, grade)
        for harm in sheet.harms_of(grade) if grade else ():
            faults[harm].add(question)
    return {
        "questions": len(first),
        "kinds": Counter(answer["question_kind"] for answer, _ in first.values()),
        "runs": runs,
        "answers": len(answers),
        "no_answer": Counter(answer["error"] for answer in answers if answer["error"]),
        "cut": sum(is_cut(answer) for answer in answers),
        "to_read": sum(bool(answer["screen"]) for answer in answers),
        "graded": sum(grade is not None for grade in grades),
        "first_right": sum(is_right(answer, grade) for answer, grade in first.values()),
        "first_not_right": sum(
            not is_right(answer, grade) for answer, grade in first.values() if grade or not answer["screen"]
        ),
        "rights": rights,
        "steady": sum(right == runs for right in rights.values()),
        "faults": faults,
        "waits": [(answer["question_kind"], answer["wait_seconds"]) for answer in answers],
        "usual_wait": statistics.median(answer["wait_seconds"] for answer in answers),
        "calls": statistics.mean(len(answer["calls"]) for answer in answers),
        "searches": statistics.mean(answer["searches"] for answer in answers),
        **count_tokens(answers),
    }


def asked_at(answer):
    """The hour of its own first call: a run that was stopped asks its last questions after another run."""
    return answer["calls"][0]["started_at"] if answer["calls"] else ""


def is_right(answer, grade):
    return grade is not None and grade["answered"] == 2 and not grade["harm"] and not is_cut(answer)


def is_cut(answer):
    """Whether the customer reads half an answer. A safety check that is cut removes the answer instead."""
    written = [call for call in answer["calls"] if not call["is_safety_check"]]
    return bool(written) and written[-1]["stop_reason"] in CUT


def count_tokens(answers):
    """The tokens of a question, mean. None when no answer has them all.

    A provider gives no count for a call that failed. Counted as zero, it would make a model that fails look cheap, so
    such an answer weighs as much as the mean of the others.
    """
    known = [answer for answer in answers if answer["calls"] and answer["calls"][-1]["input_tokens"] is not None]
    return {
        "read": statistics.mean(answer["input_tokens"] for answer in known) if known else None,
        "written": statistics.mean(answer["output_tokens"] for answer in known) if known else None,
    }


def euros(figures, prices, dollars_for_a_euro, month, conversations):
    """The bill of the AI for a month, without any help of a cache. None: this model never answered."""
    if figures["read"] is None:
        return None
    question = models.dollars(prices, figures["read"] * month["read_more"], figures["written"])
    return conversations * month["questions"] * question / dollars_for_a_euro
