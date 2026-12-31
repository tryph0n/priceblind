"""Prints what grade.py found: for each shop, the verdicts, the figures and the advice, as Markdown.

What a test asks and what its verdict means come from its plan, in advice.toml: no text here says it a second time.
"""

import calendar
import itertools
import json
from datetime import date

from benchmarks import advice, basis, logs, sheet, shops, trust, ways

MONTHS = {True: 6, False: 3}  # how long a result holds: does the name of the model always give the same version?
HOLDS = {True: "holds", False: "FAILS", None: "cannot say yet"}
GIVE_IT = " Give its series to this command to see them."
READ_IT = " Give its series with --reader 1 to see them: the sheet holds the answers of each way."
BETTER = {"right": "more often right", "steady": "right each time"}
# The faults of `count_rules` of figures.py. What the AI wrote is counted before the filter and the safety check.
FAULTS = {
    "shown": "False rule on the screen",
    "shown_not_law": "The same, without the rights of the law",
    "written": "False rule written",
    "repeated_on_screen": "True rule in the words of the AI, on the screen",
    "repeated": "The same, written",
    "lost": "Good sentence lost",
    "by_the_program": "Wrong line of the program",
}
BLOCKS = {trust.RULES: "the screens on the rules of the shop", trust.OTHERS: "all the other screens"}
# What `count_prices` of figures.py counts.
PRICES = {
    "complete": "Complete answer",
    "empty": "Empty answer",
    "false_amount": "False amount",
    "wrong_amount": "Wrong amount, or right for another question",
    "false_statement": "False statement",
}


def print_who_grades(decided):
    """Whose grades are behind all the figures below. decided: `Grades` of final.py."""
    print("The grade of a person counts, the lowest one when several read a screen.")
    if decided.graders:
        print(
            "A screen that no person has to read gets the lower grade of the two AI graders, with each mistake that one"
            " of them saw. It counts only in the shop and for the questions where they passed their own test."
        )
    print()


def print_reading(decided, left):
    """What a person still has to read, and what the drawn screens prove. decided: `Grades` of final.py."""
    if not decided.voting:
        return
    if left:
        print(f"NOT FINISHED: {say_screens(len(left))} of the voting models wait for a person, by benchmarks.waiting\n")
    if decided.gone:
        print(f"Drawn, and in no run that counts any more: {say_screens(decided.gone)}. Others take their places\n")
    if not (drawn := len(decided.drawn)):
        if not left and decided.rule["unflagged"]:
            print("No screen drawn among those where the graders saw nothing wrong: there is none that nobody reads\n")
        return
    unread = sum(not decided.find_first(answer) for answer in decided.drawn.values())
    print(
        f"Drawn among the screens where the graders saw nothing wrong, to be read too: {drawn}. Read: {drawn - unread}."
        f" With a fault: {len(decided.list_faults(decided.drawn.values()))}."
    )
    print(say_what_a_fault_asks(decided.rule))
    if decided.opened:
        print(f"Opened by these faults: {', '.join(map(BLOCKS.get, decided.opened))}.")
    if not unread:
        print(say_share_of_faults(decided))
    print()


def say_screens(count):
    return f"{count} screen" if count == 1 else f"{count} screens"


def say_what_a_fault_asks(rule):
    if rule["faults_open"] == 1:
        return "A fault in one of them asks a person to read all the screens of its block."
    return (
        f"The first fault of a block draws {rule['unflagged']} more. {rule['faults_open']} faults in a block ask a"
        " person to read all its screens."
    )


def say_share_of_faults(decided):
    """Only the first draw is counted: the size of what follows depends on the faults seen, and this limit does not hold
    for such a count.
    """
    first = list(decided.drawn.values())[: decided.rule["unflagged"]]
    faults, total = len(decided.list_faults(first)), len(first)
    share = 100 * (1 - advice.at_least(total - faults, total))
    return f"Faults in the first {total}: {faults}. At most {share:.1f} % of such screens have one (one-sided, 95 %)."


def print_test(test, plan, month):
    """test: what is known of each model in one shop, with the same program on the same machine."""
    run = test[0]["runs"][0]
    days = sorted({run["started_at"][:10] for found in test for run in found["runs"]})
    prices = sorted({found["prices_seen_on"] for found in test})
    print(f"## {run['shop_id']}: {run['questions']} questions, {run['shop_products']} products, {run['shop_language']}")
    print(f"\n{plan['title']}")
    print(f"Limits of {plan['decided']}, for {plan['questions']} questions asked {plan['runs']} times.")
    place = f", from {run['deployment']['country']}" if run["deployment"] else ""  # a public copy does not say it
    print(f"Program {run['program_commit'] or 'without a commit'}{place}.")
    print(f"Asked: {', '.join(days)}. Prices without tax, read on {', '.join(prices)}.")
    print("\n".join([*basis.list_changes(run), ""]))
    for found in test:
        for mark in found["marks"]:
            print(f"- MARKED, not to be published: {mark}")
        for one in found["runs"]:
            if not one["finished"]:
                print(f"- NOT FINISHED: {', '.join([one['series'], one['label'], *one['stops'][-1:]])}")
        if found["again"]:
            print(f"- NOT COUNTED, {found['label']} by the same program: {', '.join(found['again'])}")
        for repeat in found["repeats"]:
            print_repeat_of_a_round(found, repeat)
        if found["variants"]:
            names = ", ".join(found["variants"])
            print(f"- Other tests (another program, options or machine), {found['label']}: {names}.")
            print(
                "  If a limit stopped one of them, only a change that asks for a new test gives this model a new try:"
            )
            print("  see docs/going-live.md.")
    print()
    answered = {name_of(found, test): found for found in test if found["figures"]}
    print_table(
        ["Verdict", *(f"{stop['title']}{say_limit(stop, plan)}" for stop in plan["stops"].values())],
        {
            name: [
                say_verdict(found["verdict"], plan),
                *(say_stop(stop, found["verdict"]["refused"]) for stop in found["verdict"]["stops"].values()),
            ]
            for name, found in answered.items()
        },
    )
    print("Reported, without a limit:\n")
    print_table(
        [
            *("Answers graded", "Questions with a small false fact", "Right each time", "No answer", "Usual wait"),
            *("Calls + searches", *(f"{count:,} conversations a month" for count in month["conversations"])),
        ],
        {name: [*describe(found), *map(euros, found["bills"].values())] for name, found in answered.items()},
    )
    for name, found in answered.items():
        print_faults(name, found)
    print_advice(answered, plan, month)


def print_repeat_of_a_round(found, repeat):
    """What the section of a round says of one of its repeats. repeat: from `study_repeat` of grade.py.

    A fault that a repeat shows is said here, whatever the verdict above: the rule on the verdict must not hide it.
    """
    series = [run["series"] for run in repeat["runs"] if run["run_id"] in repeat["given"]]
    series += [f"{run['series']} (in the folder)" for run in repeat["runs"] if run["run_id"] not in repeat["given"]]
    way = repeat["runs"][0]["way"]
    name = f"{found['label']}, repeat {repeat['number']}{'' if way == ways.BLIND else f', prices {way}'}"
    print(f"- {name}, {', '.join(series)}: it gives no verdict and changes none.")
    more = GIVE_IT if way == ways.BLIND else READ_IT  # this command gives a section to the runs of the program only
    print_danger(name, repeat, "" if repeat["given"] else more)


def print_danger(name, repeat, more=""):
    """The danger that a repeat shows, and its answers that no grade counts for yet: a danger can still be in them."""
    if repeat["danger"]:
        word = "question" if len(repeat["danger"]) == 1 else "questions"
        found = f"{name}, {word} {', '.join(repeat['danger'])}"
        print(f"- DANGER in {found}. Read these answers before you trust the round.{more}")
    if repeat["ungraded"]:
        print(f"- {name}: {repeat['ungraded']} of {repeat['figures']['to_read']} answers have no grade yet.")


def print_repeat(found):
    """The section of a repeat that the command was given: its figures, and no verdict. found: `study_repeat`."""
    run, seen = found["runs"][0], found["figures"]
    days = sorted({run["started_at"][:10] for run in found["runs"]})
    print(f"## {run['shop_id']}: {found['label']}, repeat {found['number']}\n")
    print(
        "A repeat gives no verdict and decides nothing: a second try must not replace a first one that failed"
        " (docs/going-live.md, 'Which change asks for a new test'). It shows how much the answers move. The"
        " verdict of its round is worked out from the round alone."
    )
    place = f", from {run['deployment']['country']}" if run["deployment"] else ""
    print(f"Program {run['program_commit'] or 'without a commit'}{place}.")
    print(f"Series: {', '.join(one['series'] for one in found['runs'])}. Asked: {', '.join(days)}.")
    print("\n".join([*basis.list_changes(run), ""]))
    for mark in found["marks"]:
        print(f"- MARKED, not to be published: {mark}")
    for one in found["runs"]:
        if not one["finished"]:
            print(f"- NOT FINISHED: {', '.join([one['series'], one['label'], *one['stops'][-1:]])}")
    if not seen:
        print("No answer yet.\n")
        return
    print("Reported, without a limit:\n")
    print_table(
        [
            *("Answers graded", "Questions with a small false fact", "Right each time", "No answer", "Usual wait"),
            *("Calls + searches", *(f"{count:,} conversations a month" for count in found["bills"])),
        ],
        {found["label"]: [*describe(found), *map(euros, found["bills"].values())]},
    )
    print_failures(found["label"], seen)
    print_danger(f"{found['label']}, repeat {found['number']}", found)
    for line in quote(found["label"], found["mistakes"]):
        print(line)
    print()


def print_filter(test, found, plan):
    """What each model wrote on the rules of the shop, and the decision on the filter by those that vote."""
    decision, rows = plan["filter"], {}
    for one in test:
        if rules := one["rules"]:
            vote = "" if one["runs"][0]["model"] in decision["voters"] else ", no vote"
            read = [str(rules["answers"]), f"{rules['read']} of {rules['to_read']}"]
            rows[f"{name_of(one, test)}{vote}"] = [*read, *map(say_questions, map(rules["faults"].get, FAULTS))]
    if faults := found["faults"]:
        rows["The voting models together"] = ["-", "-", *map(say_questions, map(faults.get, FAULTS))]
    print("The rules of the shop. A question counts when one of its answers has the fault:\n")
    print_table(["Answers", f"With {say_grades(decision['readers'])}", *FAULTS.values()], rows)
    if faults and not found["doubts"] and not found["missing"]:
        print(f"{say_real_shares(faults, plan['kinds'][shops.ON_RULES])}\n")
    if line := found["line"]:
        print(f"Decision on the filter: line {line}. {decision['lines'][line - 1]}\n")
        return
    print(f"Decision on the filter: {'none' if found['doubts'] else 'not finished'}.\n")
    print("".join(f"- {reason}\n" for reason in [*found["doubts"], *found["missing"]]))


def print_prices(test, judged, rule):
    """The first run of each way to give the prices, and what they decide. judged: from `judge` of compare_ways.py."""
    rows, lines = {}, []
    for found, model in zip(test, judged["models"], strict=True):
        if not model:
            continue
        vote = "" if found["runs"][0]["model"] in rule["voters"] else ", no vote"
        name, counts = f"{name_of(found, test)}{vote}", model["counts"]
        for way, run in model["runs"].items():
            seen = counts[way]
            faults = [say_questions(seen[fault]) for fault in PRICES if fault != "complete"]
            read = f"{seen['read']} of {seen['to_read']}"
            rows[f"{name}, {way}"] = [f"{run['series']}, {run['run_id']}", read, str(len(seen["complete"])), *faults]
            if way != ways.BLIND and (mark := logs.mark(run)):
                lines.append(f"- MARKED, not to be published: {name}, {way}: {mark}")
            # The lines of the model quote those of the program, but for a run of a series that was not given.
            already = found["mistakes"] if way == ways.BLIND else {}
            lines += quote(
                f"{name}, {way}", {code: one for code, one in model["mistakes"][way].items() if code not in already}
            )
        for way, decision, texts, faults in (
            (ways.TAGS, model["tags"], rule["tags"], ()),
            (ways.GIVEN, model["hiding"], rule["hiding"], rule["hiding"]["faults"]),
        ):
            if decision:
                splits = [say_split(count, counts[way], counts[ways.BLIND]) for count in ("complete", *faults)]
                if way == ways.TAGS:
                    splits += [
                        f"{PRICES[fault]}: {len(counts[way][fault])} against {len(counts[ways.BLIND][fault])}"
                        f" (rejected from {limit} more)"
                        for fault, limit in texts["more_faults"].items()
                    ]
                lines.append(f"- {name}, {way} against blind: {texts[decision]} {'; '.join(splits)}.")
            else:
                reasons = [f"{one}: {reason}" for one in (ways.BLIND, way) for reason in model["problems"][one]]
                lines.append(f"- {name}, {way} against blind: no decision yet. {'; '.join(reasons)}.")
    print("The three ways to give the prices to the AI, by the first run of each one, on the same questions:\n")
    print_table(["Run", "Answers graded", *PRICES.values()], rows)
    print("\n".join([*lines, ""]))
    print(
        "The faults of `tags` are compared by their numbers of questions, not question by question. p is the chance"
        f" that luck alone gives such a split: clear under {rule['tags']['luck']} for complete answers, under"
        f" {rule['hiding']['luck_of_a_fault']} for each fault of `given`. One grade"
        " that counts is enough for each screen.\n"
    )
    if together := judged["together"]:
        print(f"Decision on the prices, by the voting models together: {rule['tags'][together]}\n")
    else:
        print(f"Decision on the prices, by the voting models together: none yet. {'; '.join(judged['why_not'])}.\n")


def say_split(count, first, second):
    more, less = len(first[count] - second[count]), len(second[count] - first[count])
    questions = "question" if more == 1 else "questions"
    return f"{PRICES[count]}: {more} {questions} more, {less} less (p = {advice.sign_test(more, less):.4f})"


def say_real_shares(faults, total):
    """What the counts of the voting models prove, for other questions like these. It decides no line."""
    shown, lost, written = (len(faults[fault]) for fault in ("shown", "lost", "written"))
    stopped = len(faults["written"] - faults["shown"])
    at_most = [f"at most {100 * (1 - advice.at_least(total - seen, total)):.1f} %" for seen in (shown, lost)]
    counts = (
        f"Of {total} questions: a false rule of the AI on the screen in {shown} (real share: {at_most[0]}), a good"
        f" sentence lost in {lost} ({at_most[1]})."
    )
    if not written:
        return (
            f"{counts}\nRecall of the filter: none. The AI wrote no false rule, so this test does not show what the"
            " filter stops."
        )
    return (
        f"{counts}\nRecall of the filter: of the {written} question{'s' if written > 1 else ''} where the AI wrote a"
        f" false rule, {stopped} had none on the screen (real share: at least"
        f" {100 * advice.at_least(stopped, written):.1f} %)."
    )


def say_questions(names):
    return f"{len(names)}: {', '.join(sorted(names))}" if names else "0"


def say_grades(count):
    return f"{count} grade" if count == 1 else f"{count} grades"


def say_limit(stop, plan):
    """The limit as the verdict counts it, like ": at most 1 of 60 questions"."""
    over = f" over {stop['over_seconds']} s" if "over_seconds" in stop else ""
    limit = f"at most {stop['at_most']}" if "at_most" in stop else f"at least {stop['at_least']}"
    return f"{over}: {limit} of {advice.size_of(stop, plan)} {'answers' if over else 'questions'}"


def say_stop(stop, refused):
    return str(stop["seen"]) if refused else f"{stop['seen']}, {HOLDS[stop['holds']]}"


def say_verdict(verdict, plan):
    if verdict["refused"]:
        return "no verdict"
    return {True: plan["passed"], False: "stopped by a limit", None: "cannot say yet"}[verdict["passed"]]


def name_of(found, test):
    """The label, and what tells two rows with the same label apart: other options, another machine that serves it..."""
    run, same = found["runs"][0], [other["runs"][0] for other in test if other["label"] == found["label"]]
    differ = [name for name in basis.SAME_MODEL if any(other[name] != run[name] for other in same)]
    return ", ".join([found["label"], *(f"{basis.SAME_MODEL[name]} {json.dumps(run[name])}" for name in differ)])


def print_table(titles, rows):
    print(f"| | {' | '.join(titles)} |\n|{' --- |' * (len(titles) + 1)}")
    for name, cells in rows.items():
        print(f"| {name} | {' | '.join(cells)} |")
    print()


def describe(found):
    seen = found["figures"]
    whole = found["finished"] and seen["graded"] == seen["to_read"] and not found["waiting"]
    return [
        f"{seen['graded']} of {seen['to_read']}",
        str(len(seen["faults"]["other"])),
        f"{seen['steady']} of {seen['questions']}" if whole and seen["runs"] > 1 else "-",
        f"{sum(seen['no_answer'].values())} of {seen['answers']}",
        f"{seen['usual_wait']:.1f} s",
        f"{seen['calls']:.1f} + {seen['searches']:.1f}",
    ]


def print_faults(name, found):
    print_failures(name, found["figures"])
    if count := found["without_a_grade"]:
        print(
            f"- {name}, no grade for {count} of its answers: the AI graders are not trusted for them, or did not both"
            " give a valid form for the key and the rule of today, and a person reads the answers of the voting models"
            " only"
        )
    for line in quote(name, found["mistakes"]):
        print(line)


def print_failures(name, seen):
    """The answers that did not come, and those cut short. seen: the figures, from `count` of figures.py."""
    for error, count in seen["no_answer"].items():
        print(f"- {name}, no answer ({count}): {error}")
    if cut := seen["cut"]:
        print(f"- {name}, cut before the end ({cut}): the limit of tokens in models.toml is too low")


def quote(name, mistakes):
    """One line for each mistake. A kind that a limit counts also gives the question, each message on a line."""
    lines = []
    for code, grade in mistakes.items():
        lines.append(f"- {name}, {code}, {grade['harm']}: {grade['note'] or 'no note'}")
        if set(sheet.harms_of(grade)) - {"other"}:
            lines.extend(f"    asked: {message}" for message in grade["question"].split("\n"))
    return lines


def euros(amount):
    return "not known" if amount is None else f"{amount:.2f} €" if amount < 10 else f"{amount:.0f} €"


def print_advice(answered, plan, month):
    for name, found in answered.items():
        verdict = found["verdict"]
        if verdict["refused"]:
            print(f"- {name}, no verdict: {'; '.join(verdict['refused'])}")
        if verdict["passed"] is None and verdict["missing"]:
            print(f"- {name}, cannot say yet: {'; '.join(verdict['missing'])}")
        if found["apart"]:
            print(f"- {basis.recall(name, found['apart'])}")
    passing = {name: found["figures"] for name, found in answered.items() if found["verdict"]["passed"]}
    if not passing:
        if any(found["waiting"] for found in answered.values()):
            print("\nAdvice: none yet. Screens wait for a person.\n")
        else:
            print("\nAdvice: none. No model holds every limit of the whole test.\n")
        return
    shown, ranges = advice.compare(passing), month["ranges"]
    between = [f"{low} to {high} €" for low, high in itertools.pairwise(ranges)]
    titles = [f"Under {ranges[0]} €", *between, f"Over {ranges[-1]} €"]
    print(f"\nThese models {plan['passed']}: {', '.join(passing)}.")
    for count in month["conversations"]:
        bills = {name: answered[name]["bills"][count] for name in passing}
        print(f"\nThe cheapest of them for {count:,} conversations a month, by the bill of the AI:\n")
        for title, place in zip(titles, advice.advise(passing, bills, shown, ranges), strict=True):
            print(f"- {title}: {' '.join(say_range(place, bills, shown, answered))}")
    print("\nNo mistake seen does not prove that there is never one. This holds for this shop only, until the date")
    print("above, or until the model or its price changes, or a change asks for a new test.")
    print(f"Runs: {', '.join(run['run_id'] for name in passing for run in answered[name]['runs'])}\n")


def say_range(place, bills, shown, answered):
    if not place["take"]:
        yield "none." if place["leave"] else "none, no model that holds the limits costs that."
    for name, cheaper in place["take"]:
        yield f"**{name}**, {euros(bills[name])}, a result valid until {end_of_result(answered[name])}."
        if cheaper:
            splits = [
                f"{BETTER[measure]} on {wins} questions, less on {losses}"
                for measure, wins, losses in shown[name, cheaper]
            ]
            yield f"Better than {cheaper}: {'; '.join(splits)}."
    for name, kept in place["leave"]:
        waits = [f"{answered[one]['figures']['usual_wait']:.1f} s" for one in (name, kept)]
        proof = (
            f"shows that {kept} is better" if (kept, name) in shown else f"does not show that it is better than {kept}"
        )
        yield f"{name} costs {euros(bills[name])}, and the test {proof}. Usual wait: {waits[0]}, against {waits[1]}."


def end_of_result(found):
    day = date.fromisoformat(found["tested_on"])
    months = day.month - 1 + MONTHS[(found["block"] or {}).get("pinned") is True]
    year, month = day.year + months // 12, months % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1])).isoformat()
