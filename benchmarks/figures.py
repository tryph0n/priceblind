"""The figures of one model in one shop, from the rows of its runs and the grades of its answers. It only counts.

What each figure means, and how it can mislead: benchmarks/README.md
"""

import statistics
from collections import Counter

from benchmarks import meaning, models, sheet
from benchmarks.recorder import EMPTY, is_unanswered

CUT = {"length", "model_length"}  # the words of the providers for an answer that reached its limit of tokens


def keep_first_tries(answers):
    """For the figures of a model. A failed first try stays "no answer", with its wait: its customer had nothing."""
    return [answer for answer in answers if answer["attempt"] == 1]


def keep_answered(answers):
    """For a decision on the program: the try that the provider answered. Its faults say nothing about the program."""
    return [answer for answer in answers if not is_unanswered(answer)]


def count(answers, find_grade, runs):
    """The figures of a model. find_grade: the grade of an answer, or None when nobody has read it yet.

    An answer that never came stays in each figure: it is not right, and its customer waited too. The faults are those
    of questions, not of answers: the runs ask the same questions, so they are not new proofs. A fault counts in any
    try, because its customer saw it.
    """
    every = [(answer, find_grade(answer) if answer["screen"] else None) for answer in answers]
    answers = keep_first_tries(answers)
    first, rights, faults = {}, {}, {harm: set() for harm in sheet.HARMS}
    for answer, grade in sorted(every, key=lambda pair: asked_at(pair[0])):
        question = answer["question_id"]
        for harm in sheet.harms_of(grade) if grade else ():
            faults[harm].add(question)
        if answer["attempt"] == 1:
            first.setdefault(question, (answer, grade))
            rights[question] = rights.get(question, 0) + is_right(answer, grade)
    return {
        "questions": len(first),
        "kinds": Counter(answer["question_kind"] for answer, _ in first.values()),
        "runs": runs,
        "answers": len(answers),
        "no_answer": Counter(answer["error"] for answer in answers if answer["error"]),
        "cut": sum(is_cut(answer) for answer in answers),
        "to_read": sum(bool(answer["screen"]) for answer, _ in every),
        "graded": sum(grade is not None for _, grade in every),
        "first_answers": [answer for answer, _ in first.values()],
        "first_right": sum(is_right(answer, grade) for answer, grade in first.values()),
        "first_not_right": sum(
            not is_right(answer, grade) for answer, grade in first.values() if grade or answer["error"]
        ),
        "rights": rights,
        "steady": sum(right == runs for right in rights.values()),
        "faults": faults,
        "waits": [(answer["question_kind"], answer["wait_seconds"]) for answer in answers],
        "usual_wait": statistics.median(answer["wait_seconds"] for answer in answers),
        **count_work(answers),
    }


def count_rules(answers, find_grade, readers):
    """The questions on the rules of the shop with each fault, which decide what the filter becomes. None: none asked.

    A fault on the screen counts in any run and any try, as above. What the program removed counts only in the try that
    the provider answered: a safety check that fails removes every sentence, and the filter has no part in it.
    readers: how many must have read an answer.
    """
    if not (mine := [answer for answer in answers if sheet.is_on_rules(answer)]):
        return None
    kept = keep_answered(mine)

    def read(some):
        return [(answer["question_id"], grade) for answer in some if answer["screen"] and (grade := find_grade(answer))]

    def find(has_fault, among=mine):
        return {question for question, grade in read(among) if has_fault(grade)}

    def shows_false_rule(grade, *but_for):
        """By the AI: a wrong line of the program is not its fault."""
        return "rule" in sheet.harms_of(grade) and grade["causes"].isdisjoint({"program", *but_for})

    return {
        "answers": len(kept),  # one for each question of a run: once answered, it is not asked again
        "to_read": sum(bool(answer["screen"]) for answer in mine),
        "read": sum(grade["readers"] >= readers for _, grade in read(mine)),
        "faults": {
            "shown": find(shows_false_rule),
            "shown_not_law": find(lambda grade: shows_false_rule(grade, "law")),
            "by_the_program": find(lambda grade: "program" in grade["causes"]),
            "written": find(lambda grade: grade["false_rule_written"], kept)
            | find(lambda grade: grade["false_rule_written"] and "rule" in sheet.harms_of(grade)),
            "repeated": find(lambda grade: grade["rule_repeated"], kept)
            | find(lambda grade: grade["rule_repeated"] == 2),
            "repeated_on_screen": find(lambda grade: grade["rule_repeated"] == 2),
            "lost": find(lambda grade: grade["sentence_lost"], kept),
        },
    }


def keep_compared(answers):
    """Those of one run that decide if the prices stay hidden from the AI.

    Only the questions that each way to give the prices was asked, and only the try that the provider answered.
    """
    return [answer for answer in keep_answered(answers) if not sheet.is_on_rules(answer)]


def count_prices(answers, find_grade):
    """The questions of one run with each fault, which decide if the prices stay hidden from the AI."""
    mine = keep_compared(answers)
    read = {answer["question_id"]: grade for answer in mine if answer["screen"] and (grade := find_grade(answer))}

    def find(has_it):
        return {question for question, grade in read.items() if has_it(grade)}

    return {
        "answers": len(mine),
        "to_read": sum(bool(answer["screen"]) for answer in mine),
        "read": len(read),
        "complete": find(lambda grade: grade["answered"] == 2),
        "empty": {answer["question_id"] for answer in mine if is_empty(answer)},
        "false_amount": find(lambda grade: grade["wrong_amount"]),
        "wrong_amount": find(lambda grade: grade["wrong_amount"] or grade[sheet.OTHER]),
        "false_statement": find(lambda grade: grade["false_statement"]),
    }


def list_mistakes(answers, find_grade):
    """The grade of each screen with a mistake, by its code: its note quotes the mistake in full.

    Each grade is a copy with `question`: what the customer wrote, one message on each line.
    """
    read = {sheet.code(answer): (find_grade(answer), answer) for answer in answers if answer["screen"]}
    return {
        code: {**grade, "question": answer["question"]}
        for code, (grade, answer) in read.items()
        if grade and grade["harm"]
    }


def is_empty(answer):
    """Did the customer read no sentence of the AI? It wrote none, or the check removed them all."""
    sentences = [one for message in answer["messages"] for one in message["sentences"]]
    return answer["error"] == EMPTY or all(one["removed"] for one in sentences)


def asked_at(answer):
    """The hour of its own first call: a run that was stopped asks its last questions after another run."""
    return answer["calls"][0]["started_at"] if answer["calls"] else ""


def is_right(answer, grade):
    """The rule of meaning.py, for a grade of the sheets, where an empty harm means no fault. grade: or None."""
    answered, harms = (grade["answered"], sheet.harms_of(grade)) if grade else (None, None)
    return meaning.is_right(answer["error"], is_cut(answer), answered, harms)


def is_cut(answer):
    """Does the customer read half an answer? It is the reply to the last call of a message, but for its safety check: a
    check that is cut removes the answer instead.
    """
    last = {call["message"]: call["stop_reason"] for call in answer["calls"] if not call["is_safety_check"]}
    return not CUT.isdisjoint(last.values())


def count_work(answers):
    """The calls, the searches and the tokens of a question alone, mean. No tokens: None, when no answer has them all.

    Of a conversation, only the first message counts, because the bill of a month adds what the next ones read again.

    A provider gives no count for a call that failed. Counted as zero, it would make a model that fails look cheap, so
    such an answer weighs as much as the mean of the others.
    """
    works = [[call for call in answer["calls"] if call["message"] == 1] for answer in answers]
    known = [calls for calls in works if calls and calls[-1]["input_tokens"] is not None]

    def add(name, works):
        return statistics.mean(sum(call[name] or 0 for call in calls) for calls in works) if works else None

    return {
        "calls": statistics.mean(map(len, works)),
        "searches": add("searches", works),
        "read": add("input_tokens", known),
        "written": add("output_tokens", known),
    }


def euros(figures, prices, dollars_for_a_euro, month, conversations):
    """The bill of the AI for a month, without any help of a cache. None: this model never answered."""
    if figures["read"] is None:
        return None
    question = models.dollars(prices, figures["read"] * month["read_more"], figures["written"])
    return conversations * month["questions"] * question / dollars_for_a_euro
