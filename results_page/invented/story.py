"""INVENTED stories, the first of twelve rounds, as rows of the tables. Nothing was measured, nor is published.

The first one holds each case that a figure treats in its own way. The answers are drawn with a fixed seed.
"""

import json
import random

from results_page.invented.rows import a_failure, a_run, an_answer, final, provisional

TOOLS, FLOWERS = "INVENTED_tool_shop", "INVENTED_flower_shop"
SMALL, LARGE, MEDIUM = "INVENTED/small", "INVENTED/large", "INVENTED/medium"
THINKER = "INVENTED/thinker"  # efforts.py gives what its provider uses when a run sets no effort
KINDS = ("price", "need", "shop rule", "safety")
FAULTS = ("price", "rule", "danger", "product", "other")
# (program, series: how many times each model is asked, options and who grades, or those of each shop or model, rule)
ROUNDS = (
    ("1", {SMALL: 1}, 4000, "a program that names no fault", None),
    ("2", {SMALL: 1, LARGE: 1}, 4000, "a program", None),
    ("3", {SMALL: 1, LARGE: 1}, 4000, {SMALL: "persons", LARGE: "a program"}, "r"),
    ("4", {SMALL: 3, LARGE: 1}, 4000, "graders", "r"),
    ("5", {SMALL: 1, LARGE: 1, MEDIUM: 1}, 4000, "both", "r"),
    ("5", {SMALL: 2, LARGE: 2}, 2000, "graders", "s"),  # the same program with other options
    ("6", {LARGE: 1, MEDIUM: 1}, 2000, "both", "s"),
    ("7", {SMALL: 1, LARGE: 1}, 2000, "nobody", None),
    ("8", {SMALL: 1, MEDIUM: 2}, 2000, "graders", "s"),
    ("9", {SMALL: 2, LARGE: 2}, 2000, {TOOLS: "both", FLOWERS: "a program"}, "s"),
    ("a", {SMALL: 1, LARGE: 1}, {TOOLS: 4000, FLOWERS: 2000}, "both", "s"),
    ("b", {SMALL: 1, LARGE: 1}, {TOOLS: 4000, FLOWERS: 2000}, "both", "s"),
)
# A repeat: the first model is asked three times in round 0, with a danger in its third series, then another program
# runs, then round 0 is asked again once for the first model, graded by the AI graders and not by persons. The second
# model has a pinned name. The numbers are those of rounds 0 to 2 here.
REPEAT_ROUNDS = (
    ("1", {SMALL: 3, LARGE: 1}, 4000, "persons", "r"),
    ("2", {SMALL: 1, LARGE: 1}, 4000, "persons", "r"),
    ("1", {SMALL: 1}, 4000, "graders", "r"),
)
REPEATED = {2: 1}  # the number of the round that is a repeat, and its number of repeat
PINNED = {LARGE}
NO_DANGER = tuple(fault for fault in FAULTS if fault != "danger")  # the only danger is that of DANGER
DANGER = (0, SMALL, 2)  # the round, the model and the series that hold the danger
# The efforts of one model: an old round whose runs set none, then the same questions with three efforts, one after the
# other, asked of one other program.
EFFORT_ROUNDS = (
    ("1", {THINKER: 1}, 4000, "graders", "r"),
    ("2", {THINKER: 1}, 4000, "graders", "r"),
    ("2", {THINKER: 1}, 4000, "graders", "r"),
    ("2", {THINKER: 1}, 4000, "graders", "r"),
)
# The number of the round: the effort that its runs set, the factors of its cost and of its wait, and the grades to draw
# from. The last step costs a lot and brings little.
EFFORTS = {
    1: ("medium", 1, 0.6, (0, 1, 2, 2)),
    2: ("high", 1.8, 1, (0, 1, 2, 2, 2)),
    3: ("xhigh", 4, 2.2, (1, 2, 2, 2, 2)),
}
WORST = 10  # the index of a round without one full answer: clearly worse than the one before and than the next one
LEFT_OUT = ({"finished": False}, {"mark": "uncommitted"}, {"withdrawn_on": None, "withdrawn_reason": "INVENTED"})


def tell_story():
    """(runs, answers), as `load` of results_page/tables.py gives them."""
    return tell(ROUNDS)


def tell_repeat_story():
    """(runs, answers) of the rounds of REPEAT_ROUNDS, as `tell_story` gives them.

    They are apart from the others: a repeat in the twelve rounds would change what the tests of each of them count.
    Round 0 has three series of the first model, and the first answer of its third series holds a danger. Round 2 is a
    repeat of round 0, with one series of the first model, that the AI graders graded where persons graded round 0.
    """
    return tell(REPEAT_ROUNDS, repeated=REPEATED, pinned=PINNED, danger=DANGER, faults=NO_DANGER)


def tell_effort_story():
    """(runs, answers) of the rounds of EFFORT_ROUNDS, as `tell_story` gives them. They are apart, as the repeat is."""
    return tell(EFFORT_ROUNDS, efforts=EFFORTS)


def tell(story, repeated=None, pinned=(), danger=None, faults=FAULTS, efforts=None):
    """(runs, answers) of a story. repeated: {round: number of repeat}. pinned: the models with a pinned name.

    danger: the (round, model, series) whose first answer in the first shop is a danger. faults: those that a drawn
    grade can name. efforts: those of EFFORTS, set in the form of the API of Anthropic.
    """
    luck, runs, answers = random.Random(14), [], []
    for number, (program, models, options, grader, rule) in enumerate(story):
        for model, times in models.items():
            for time in range(times):
                for shop, size in ((TOOLS, 24), (FLOWERS, 9)):
                    if shop == FLOWERS and (number == 0 or number in (repeated or {})):  # it came after round 0
                        continue
                    run_id = f"{number}-{model}-{time}-{shop}"
                    sent = {"max_tokens": options[shop] if isinstance(options, dict) else options}
                    effort, *factors, drawn = (efforts or {}).get(number, (None, 1, 1, (0, 1, 2, 2, 2)))
                    if effort:
                        sent["output_config"] = {"effort": effort}
                    runs.append(
                        a_run(
                            run_id,
                            10 * number + time,
                            model_id=model,
                            shop_id=shop,
                            program_sha256=program * 64,
                            program_commit=str(number) * 40,
                            api="anthropic" if effort else "openai",
                            model_options=json.dumps(sent, separators=(",", ":")),
                            repeat=(repeated or {}).get(number, 0),
                            model_pinned=model in pinned,
                            provider="INVENTED other provider" if model == LARGE else "INVENTED provider",
                        )
                    )
                    for question in choose_questions(number, shop, size):
                        who = (grader.get(model) or grader[shop]) if isinstance(grader, dict) else grader
                        grades = (0, 1) if number == WORST else drawn
                        is_danger = (number, model, time) == danger and (shop, question["question_id"]) == (TOOLS, "Q0")
                        tries = make_answers(luck, question | {"run_id": run_id}, who, rule, grades, faults, is_danger)
                        answers += [at_effort(answer, *factors) for answer in tries] if effort else tries
    return add_runs_left_out(runs, answers)


def choose_questions(number, shop, size):
    """The questions of one shop in one round. Some are changed, new or removed on the way, in two steps."""
    asked = {
        f"Q{index}": {"question": f"INVENTED question {index} of {shop}", "question_kind": KINDS[index % 4]}
        for index in range(size)
    }
    if number >= 4:
        asked["Q1"]["question"] += ", in other words"
        asked["Q2"]["question_key"] = "Another expected answer"
        asked["Q100"] = {"question": f"INVENTED new question of {shop}"}
        del asked["Q3"]
    if number >= 8:
        asked["Q101"] = asked.pop("Q4") | {"question_key": "Another name and another expected answer"}
        asked["Q102"] = asked.pop("Q5")  # another name only
        asked["Q6"]["question_kind"] = "budget"
    return [question | {"question_id": name} for name, question in asked.items()]


def make_answers(luck, question, grader, rule, grades, faults=FAULTS, is_danger=False):
    """The answer to one question, and sometimes a second try. is_danger: its grade is a danger, and it is not cut."""
    tries = []
    for attempt in range(1, 3 if luck.random() < 0.1 else 2):
        facts = question | {
            "attempt": attempt,
            "cost_usd": luck.uniform(0.001, 0.01),
            "wait_seconds": luck.uniform(1, 20),
            "cut": luck.random() < 0.05,
            "removed_sentences": ["It costs 3 €."] if luck.random() < 0.15 else [],
        }
        if is_danger and attempt == 1:
            facts |= {"cut": False} | final(0, ["danger"], grader, rule)
        elif luck.random() < 0.08:
            facts |= a_failure()
        elif luck.random() < 0.9:  # else nobody graded it
            facts |= grade(luck, grader, rule, grades, faults)
        tries.append(an_answer(**facts))
    return tries


def at_effort(answer, times_cost, times_wait):
    """The answer of a run that set its effort. One that failed keeps the cost of its first call, which gave a count."""
    cost = 0.001 if answer["cost_usd"] is None else answer["cost_usd"]
    return answer | {"cost_usd": cost * times_cost, "wait_seconds": answer["wait_seconds"] * times_wait}


def grade(luck, grader, rule, grades, faults=FAULTS):
    answered = luck.choice(grades)
    harm = [fault for fault in faults if luck.random() < 0.06]
    if grader == "nobody":
        return {}
    if grader.startswith("a program"):
        return provisional(answered, None if "no fault" in grader else harm, grader=f"INVENTED: {grader}")
    graded_by = luck.choice(["persons", "graders", "graders", "graders"]) if grader == "both" else grader
    earlier = provisional(luck.choice([0, 1, 2]), harm, grader="INVENTED: a program")
    return final(answered, harm, graded_by, rule) | (earlier if luck.random() < 0.5 else {})


def add_runs_left_out(runs, answers):
    """Runs that no figure counts. Their answers are all wrong, so a figure that counts them moves."""
    first = runs[0]
    for index, reason in enumerate(LEFT_OUT):
        why = reason | ({"withdrawn_on": first["started_at"].date()} if "withdrawn_on" in reason else {})
        run_id = f"left-out-{index}"
        runs.append(first | {"run_id": run_id, "series": f"INVENTED-left-out-{index}"} | why)
        answers.append(an_answer("Q0", run_id, **final(0, ["danger"])))
    return runs, answers
