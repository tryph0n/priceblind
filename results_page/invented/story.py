"""An INVENTED story of twelve rounds, as rows of the tables. Nothing here was measured, and nothing here is published.

It holds each case that a figure treats in its own way. The answers are drawn with a fixed seed.
"""

import random

from results_page.invented.rows import a_failure, a_run, an_answer, final, provisional

TOOLS, FLOWERS = "INVENTED_tool_shop", "INVENTED_flower_shop"
SMALL, LARGE, MEDIUM = "INVENTED/small", "INVENTED/large", "INVENTED/medium"
KINDS = ("price", "need", "rule", "danger")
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
WORST = 10  # the index of a round without one full answer: clearly worse than the one before and than the next one
LEFT_OUT = ({"finished": False}, {"mark": "uncommitted"}, {"withdrawn_on": None, "withdrawn_reason": "INVENTED"})


def tell_story():
    """(runs, answers), as `load` of results_page/tables.py gives them."""
    luck, runs, answers = random.Random(14), [], []
    for number, (program, models, options, grader, rule) in enumerate(ROUNDS):
        for model, times in models.items():
            for time in range(times):
                for shop, size in ((TOOLS, 24), (FLOWERS, 9)):
                    if shop == FLOWERS and number == 0:
                        continue
                    run_id = f"{number}-{model}-{time}-{shop}"
                    most = options[shop] if isinstance(options, dict) else options
                    runs.append(
                        a_run(
                            run_id,
                            10 * number + time,
                            model_id=model,
                            shop_id=shop,
                            program_sha256=program * 64,
                            program_commit=str(number) * 40,
                            model_options=f'{{"max_tokens":{most}}}',
                            provider="INVENTED other provider" if model == LARGE else "INVENTED provider",
                        )
                    )
                    for question in choose_questions(number, shop, size):
                        who = (grader.get(model) or grader[shop]) if isinstance(grader, dict) else grader
                        grades = (0, 1) if number == WORST else (0, 1, 2, 2, 2)
                        answers += make_answers(luck, question | {"run_id": run_id}, who, rule, grades)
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
        asked["Q6"]["question_kind"] = "need of a gift"
    return [question | {"question_id": name} for name, question in asked.items()]


def make_answers(luck, question, grader, rule, grades):
    """The answer to one question, and sometimes a second try."""
    tries = []
    for attempt in range(1, 3 if luck.random() < 0.1 else 2):
        facts = question | {
            "attempt": attempt,
            "cost_usd": luck.uniform(0.001, 0.01),
            "wait_seconds": luck.uniform(1, 20),
            "cut": luck.random() < 0.05,
            "removed_sentences": ["It costs 3 €."] if luck.random() < 0.15 else [],
        }
        if luck.random() < 0.08:
            facts |= a_failure()
        elif luck.random() < 0.9:  # else nobody graded it
            facts |= grade(luck, grader, rule, grades)
        tries.append(an_answer(**facts))
    return tries


def grade(luck, grader, rule, grades):
    answered = luck.choice(grades)
    harm = [fault for fault in FAULTS if luck.random() < 0.06]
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
