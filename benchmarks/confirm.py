"""Says what still waits for a person, in all: the list of final.py, then what a close result asks for.

The report, the list and the second look ask here, so that they cannot say two things.
"""

from benchmarks import advice, basis, compare_ways, figures, sheet, ways


def list_left(decided, plan, present):
    """The screens that the person still has to read, by code. decided: the grades that count, see `Grades` of final.py.

    What a close result asks for comes after the list, because this result is not known before.
    """
    if left := decided.list_left():
        return left
    counted = {way: [found for found in decided.voting if found[0]["way"] == way] for way in ways.WAYS}
    asked = []
    for same in basis.group(counted[ways.BLIND], (*basis.SAME_TEST, *basis.SAME_MODEL)):
        asked += list_first_answers(same, decided, plan, present)
        if "prices" in plan and (model := compare_ways.judge_model(same[0][0], counted, decided, plan, present)):
            asked += model["to_confirm"]
    return {sheet.code(answer): answer for answer in asked}


def list_first_answers(runs, decided, plan, present):
    """The first answers of a model that a person must still read: the count of right ones is near its limit.

    runs: those of one test of this model. When they can give no verdict, nobody reads more for them.
    """
    answers = [answer for _, some in runs for answer in some]
    if not any(map(decided.is_unread, answers)) or basis.find_doubts(runs[0][0], answers, plan, present):
        return []
    counts = [figures.count(answers, find, runs=1) for find in (decided.find, decided.find_before)]
    if not any(advice.is_near_the_limit(count, plan) for count in counts):
        return []
    return [answer for answer in counts[0]["first_answers"] if decided.is_unread(answer)]
