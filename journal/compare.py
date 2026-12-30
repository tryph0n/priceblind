"""Compares two rounds, question by question: the reference that journal/site/compare.js must give again.

The same questions are asked twice, so only those that moved say something: the exact test of McNemar counts them.
"""

from benchmarks import advice
from journal import figures

# What became of a question, in the order of the page. The first three are compared, and the first two decide.
KINDS = ("worse", "better", "same", "not_compared", "changed", "new", "removed")


def compare(book, view):
    """Compare two rounds for one model: the one of `against`, and the last other one that the filters keep.

    "better" is always better in the newer of the two, whichever of them `against` names.

    rounds: their keys, the older first. ask: "another round" when there are not two, "one model" when the filters keep
    several. There is then nothing else.
    sources: that of each round. When they differ, or when neither round has the one that the reader chose, nothing is
    counted or tested, and is_comparable is False.
    counts: {kind: how many questions}. test: see `weigh`. Both are on all the questions: a filter on the outcome
    only chooses the rows, by the newer answer.
    rows: {kind, before, after, moved}. before, after: the places of the first answers, or None. moved: what is not the
    same in an answer that is compared, "answer", "harm" or both. It can move in a question that stays "same".
    """
    view = figures.VIEW | view
    found = {
        **{"ask": None, "rounds": None, "sources": [None, None], "is_comparable": False},
        **{"counts": None, "test": None, "rows": []},
    }
    # A question can get another kind between two rounds and stay the same: the newer kind says if the filter keeps it.
    kinds, runs = view["filters"].get("question_kind"), view["filters"] | {"question_kind": []}
    others = [test for test in figures.keep_tests(book, {"filters": runs}) if test["run"]["round"] != view["against"]]
    if not others or view["against"] not in book["rounds"]:
        return found | {"ask": "another round"}
    pair = view["against"], figures.find_last_round(book, others)
    found["rounds"] = sorted(pair, key=lambda key: book["rounds"][key]["place"])
    sides = [figures.keep_tests(book, {"filters": runs | {"round": [key]}}) for key in found["rounds"]]
    if len({test["run"]["model_id"] for tests in sides for test in tests}) > 1:
        return found | {"ask": "one model"}
    sources = find_sources(book, view, sides)
    is_comparable = sources[0] is not None and sources[0] == sources[1] and view["source"] in (None, sources[0])
    graded = [test for tests in sides for test in tests if is_comparable and figures.is_graded_by(test, sources[0])]
    compared = {answer["place"] for answer in list_firsts(graded)}
    pairs = match(book["data"]["questions"], *map(list_firsts, sides))
    pairs = [pair for pair in pairs if figures.is_kept(kinds, (pair[2] or pair[1])["question_kind"])]
    rows = [describe(*pair, sources, compared) for pair in pairs]
    counts = {kind: sum(row["kind"] == kind for row in rows) for kind in KINDS}
    answers = book["answers"]
    if any(view["outcome"].values()):
        newer = [row for row in rows if row["after"] is not None]
        rows = [row for row in newer if figures.passes(answers[row["after"]], view, sources[1])]

    def order(row):
        side = 0 if row["after"] is None else 1
        return KINDS.index(row["kind"]), figures.rank(answers[row[("before", "after")[side]]], sources[side])

    return found | {
        "sources": sources,
        "is_comparable": is_comparable,
        "counts": counts if is_comparable else None,
        "test": weigh(counts["better"], counts["worse"]) if is_comparable else None,
        "rows": sorted(rows, key=order),
    }


def find_sources(book, view, sides):
    """The source that the reader chose, or that of the newer round. A round without it has its own."""

    def find_own(tests):
        rounds = [test["run"]["round"] for test in tests]
        return figures.find_source(book, view | {"source": None, "filters": view["filters"] | {"round": rounds[:1]}})

    wanted = figures.find_source(book, view) if view["source"] is not None else find_own(sides[1])
    return [
        wanted if any(figures.is_graded_by(test, wanted) for test in tests) else find_own(tests) if tests else None
        for tests in sides
    ]


def list_firsts(tests):
    return [answers[0] for test in tests for answers in test["asked"].values()]


def match(questions, old, new):
    """Each question once: [(is it the same?, its older answer or None, its newer one or None), ...].

    A changed question has other words or another expected answer. The same name finds it, else the same words.
    """

    def name_of(answer):
        return questions[answer["question"]]["shop_id"], answer["question_id"]

    def words_of(answer):
        return questions[answer["question"]]["shop_id"], questions[answer["question"]]["question"]

    left, found = {answer["place"]: answer for answer in old}, {}
    for key in (lambda answer: answer["question"], name_of, words_of):
        waiting = {}
        for answer in left.values():
            waiting.setdefault(key(answer), answer)
        for answer in new:
            if answer["place"] not in found and (twin := waiting.pop(key(answer), None)):
                found[answer["place"]] = left.pop(twin["place"])
    pairs = [(found.get(answer["place"]), answer) for answer in new]
    return [
        *((old is not None and old["question"] == answer["question"], old, answer) for old, answer in pairs),
        *((False, answer, None) for answer in left.values()),
    ]


def describe(is_same, old, new, sources, compared):
    """The row of one question. compared: the places of the answers whose test has grades of the compared source."""
    row = {"before": old and old["place"], "after": new and new["place"], "moved": []}
    if old is None or new is None:
        return row | {"kind": "new" if old is None else "removed"}
    if not is_same:
        return row | {"kind": "changed"}
    results = [figures.read_result(answer, source) for answer, source in zip((old, new), sources, strict=True)]
    if not compared.issuperset((old["place"], new["place"])) or "ungraded" in results:
        return row | {"kind": "not_compared"}
    harms = [figures.read_harms(answer, source) for answer, source in zip((old, new), sources, strict=True)]
    if results[0] != results[1]:
        row["moved"].append("answer")
    if None not in harms and harms[0] != harms[1]:
        row["moved"].append("harm")
    if (results[0] == "right") == (results[1] == "right"):
        return row | {"kind": "same"}
    return row | {"kind": "better" if results[1] == "right" else "worse"}


def weigh(better, worse):
    """The exact test of McNemar, on both sides: {p, result}. result: "better", "worse" or "cannot tell".

    When chance alone decides, each question that moved goes one way or the other, as a coin does. Few moves can never
    be clear, so an unclear result does not say that nothing changed.
    """
    p = advice.sign_test(better, worse)
    return {"p": p, "result": "cannot tell" if p > advice.LUCK else "better" if better > worse else "worse"}
