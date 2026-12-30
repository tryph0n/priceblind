"""Compares two sides, question by question: the reference that results_page/site/compare.js must give again.

A side is one model in one round: the same model in two rounds, or two models, in one round or in two.

The same questions are asked twice, so only those that moved say something: the exact test of McNemar counts them.
"""

from benchmarks import advice
from results_page import figures

# What became of a question, in the order of the page. The first three are compared, and the first two decide.
CHANGES = ("worse", "better", "same", "not_compared", "changed", "new", "no_longer_asked")


def compare(opened, view):
    """Compare the side of `against` and `against_model` with the last other round that the filters keep.

    The filters choose the other side: a model, a round and its shops. A shop that they hide there is left out of both
    sides, else its questions would seem new or no longer asked. The program, options and provider of the side of
    `against` are those that it had.

    rounds, models: of each side, the round before first. "better" is always better on the after side: in the round
    after, whichever of them `against` names. In one round, the side of `against` is the first.
    ask: "another round" when there are not two sides, "one model" when the filters keep several in the last round,
    "not asked" when the side of `against` has no answer in these shops: no question is then new or no longer asked.
    There is then nothing else, but the rounds for "one model", and the rounds and the models for "not asked".
    sources: that of each side. When they differ, or when neither side has the one that the visitor chose, nothing is
    counted or tested, and is_comparable is False.
    counts: {change: how many questions}. sign_test: see `weigh`. Both are on all the questions: a filter on the outcome
    only chooses the rows, by the answer of the after side.
    rows: {change, before, after, moved}. before, after: the indexes of the first answers, or None. moved: what is not
    the same in an answer that is compared, "answer", "harm" or both. It can move in a question that stays "same".
    """
    view = figures.VIEW | view
    found = {
        **{"ask": None, "rounds": None, "models": None, "sources": [None, None], "is_comparable": False},
        **{"counts": None, "sign_test": None, "rows": []},
    }
    # A question can get another kind of question between two rounds and stay the same: the after side says if the
    # filter keeps it.
    kinds, runs = view["filters"].get("question_kind"), view["filters"] | {"question_kind": []}

    def is_against(run):
        return run["round"] == view["against"] and view["against_model"] in (None, run["model_id"])

    def find_round_index(key):
        return opened["rounds"][key]["index"]

    others = [cell for cell in figures.keep_cells(opened, {"filters": runs}) if not is_against(cell["run"])]
    if not others or view["against"] not in opened["rounds"]:
        return found | {"ask": "another round"}
    last = figures.find_last_round(opened, others)
    found["rounds"] = sorted((view["against"], last), key=find_round_index)
    kept = [cell for cell in others if cell["run"]["round"] == last]
    model, *more = {cell["run"]["model_id"] for cell in kept}
    if more:
        return found | {"ask": "one model"}
    other = model if view["against_model"] is None else view["against_model"]
    side = {"round": [last], "model_id": [model]}
    hidden = list_shops(figures.keep_cells(opened, {"filters": side})) - list_shops(kept)
    shops = [shop for shop in list_shops(opened["cells"]) - hidden if figures.is_kept(runs.get("shop_id"), shop)]
    both = [{"shop_id": shops, "round": [view["against"]], "model_id": [other]}, {"shop_id": shops} | side]
    both.sort(key=lambda filters: find_round_index(*filters["round"]))
    found["models"] = [name for filters in both for name in filters["model_id"]]
    sides = [figures.keep_cells(opened, {"filters": filters}) for filters in both]
    if not all(sides):
        return found | {"ask": "not asked"}
    sources = find_sources(opened, view, both, sides)
    is_comparable = sources[0] is not None and sources[0] == sources[1] and view["source"] in (None, sources[0])
    graded = [cell for cells in sides for cell in cells if is_comparable and figures.is_graded_by(cell, sources[0])]
    compared = {answer["index"] for answer in list_firsts(graded)}
    pairs = match(opened["data"]["questions"], *map(list_firsts, sides))
    pairs = [pair for pair in pairs if figures.is_kept(kinds, (pair[2] or pair[1])["question_kind"])]
    rows = [describe(*pair, sources, compared) for pair in pairs]
    counts = {change: sum(row["change"] == change for row in rows) for change in CHANGES}
    answers = opened["answers"]
    if any(view["outcome"].values()):
        answered = [row for row in rows if row["after"] is not None]
        rows = [row for row in answered if figures.passes(answers[row["after"]], view, sources[1])]

    def order(row):
        side = 0 if row["after"] is None else 1
        return CHANGES.index(row["change"]), figures.rank(answers[row[("before", "after")[side]]], sources[side])

    return found | {
        "sources": sources,
        "is_comparable": is_comparable,
        "counts": counts if is_comparable else None,
        "sign_test": weigh(counts["better"], counts["worse"]) if is_comparable else None,
        "rows": sorted(rows, key=order),
    }


def find_sources(opened, view, both, sides):
    """The source that the visitor chose, or that of the after side. A side without it has its own.

    In one round neither side is after the other: the two models together give the source, whichever
    `against_model` names.
    both: the filters of each side. sides: the cells that they keep.
    """
    before, after = both
    if before["round"] == after["round"]:
        after = after | {"model_id": before["model_id"] + after["model_id"]}
    own = [figures.find_source(opened, {"source": None, "filters": filters}) for filters in both]
    wanted = figures.find_source(opened, {"source": view["source"], "filters": after})
    return [
        wanted if any(figures.is_graded_by(cell, wanted) for cell in cells) else its_own
        for cells, its_own in zip(sides, own, strict=True)
    ]


def list_shops(cells):
    return {cell["run"]["shop_id"] for cell in cells}


def list_firsts(cells):
    return [answers[0] for cell in cells for answers in cell["asked"].values()]


def match(questions, before, after):
    """Each question once: [(is it the same?, its answer before or None, its answer after or None), ...].

    A changed question has other words or another expected answer. The same name finds it, else the same words.
    """

    def name_of(answer):
        return questions[answer["question_index"]]["shop_id"], answer["question_id"]

    def words_of(answer):
        return questions[answer["question_index"]]["shop_id"], questions[answer["question_index"]]["question"]

    left, found = {answer["index"]: answer for answer in before}, {}
    for key in (lambda answer: answer["question_index"], name_of, words_of):
        waiting = {}
        for answer in left.values():
            waiting.setdefault(key(answer), answer)
        for answer in after:
            if answer["index"] not in found and (twin := waiting.pop(key(answer), None)):
                found[answer["index"]] = left.pop(twin["index"])
    pairs = [(found.get(answer["index"]), answer) for answer in after]
    return [
        *(
            (twin is not None and twin["question_index"] == answer["question_index"], twin, answer)
            for twin, answer in pairs
        ),
        *((False, answer, None) for answer in left.values()),
    ]


def describe(is_same, before, after, sources, compared):
    """The row of one question. compared: the indexes of the answers whose cell has grades of the compared source."""
    row = {"before": before and before["index"], "after": after and after["index"], "moved": []}
    if before is None or after is None:
        return row | {"change": "new" if before is None else "no_longer_asked"}
    if not is_same:
        return row | {"change": "changed"}
    results = [figures.read_result(answer, source) for answer, source in zip((before, after), sources, strict=True)]
    if not compared.issuperset((before["index"], after["index"])) or "ungraded" in results:
        return row | {"change": "not_compared"}
    harms = [figures.read_harms(answer, source) for answer, source in zip((before, after), sources, strict=True)]
    if results[0] != results[1]:
        row["moved"].append("answer")
    if None not in harms and harms[0] != harms[1]:
        row["moved"].append("harm")
    if (results[0] == "right") == (results[1] == "right"):
        return row | {"change": "same"}
    return row | {"change": "better" if results[1] == "right" else "worse"}


def weigh(better, worse):
    """The exact test of McNemar, on both sides: {p, result}. result: "better", "worse" or "cannot tell".

    When chance alone decides, each question that moved goes one way or the other, as a coin does. Few moves can never
    be clear, so an unclear result does not say that nothing changed.
    """
    p = advice.sign_test(better, worse)
    return {"p": p, "result": "cannot tell" if p > advice.LUCK else "better" if better > worse else "worse"}
