"""A grade given by hand on the page: what it still needs, the form that it fills, and how the browser keeps it."""

import json
from itertools import product

import pytest
from page_bridge import call, export, run_page

from benchmarks import logs, reading, sheet

EXPECTED, GRADE, KEYS = "calc/expected.js", "calc/grade.js", "calc/keys.js"
SAVED, WAY = "calc/saved-grade.js", "calc/way.js"
NOTHING = {
    "answered": None,
    "hasMistake": None,
    "kinds": [],
    "isOtherAmount": False,
    "proof": [],
    "rules": [],
    "hasNoRule": False,
    "isLost": None,
    "isProgram": False,
    "isLaw": False,
    "hasDoubt": False,
    "remark": "",
    "question": "",
}
FATES = {"kept": "kept", "removed": "removed", "unsafe": "removed by the safety check"}
PLAIN = {"number": 1, "code": "A1-00000001", "is_on_rules": False, "written": []}
# On a rule of the shop: a sentence that the customer read, one that the program removed, one that the safety check did.
ON_RULES = PLAIN | {
    "is_on_rules": True,
    "written": [{"message": 1, "sentence": name, "fate": fate} for name, fate in FATES.items()],
}
UNSAFE_ONLY = ON_RULES | {"written": ON_RULES["written"][:1] + ON_RULES["written"][2:]}


def grade(**said):
    """A grade with only this said. `rules` names the marked sentences: {"kept": False} is a false one that was read."""
    places = {name: place for place, name in enumerate(FATES)}
    rules = [
        {"place": places[name], "isTrue": is_true, "isKept": name == "kept", "sentence": name}
        for name, is_true in said.pop("rules", {}).items()
    ]
    return NOTHING | {"rules": rules} | said


@pytest.mark.parametrize(
    ("answer", "said", "missing"),
    [
        pytest.param(PLAIN, {}, "answered", id="nothing"),
        pytest.param(PLAIN, {"answered": 2}, "mistake", id="only that it is full"),
        pytest.param(PLAIN, {"answered": 2, "hasMistake": False}, None, id="full, no mistake"),
        pytest.param(PLAIN, {"answered": 2, "hasMistake": True}, "kinds", id="a mistake of no kind"),
        pytest.param(PLAIN, {"answered": 0, "hasMistake": True, "isOtherAmount": True}, None, id="only an amount"),
        pytest.param(
            PLAIN,
            {"answered": 2, "hasMistake": True, "isOtherAmount": True},
            "other_amount",
            id="a full answer to else",
        ),
        pytest.param(PLAIN, {"answered": 1, "hasMistake": True, "kinds": ["rule"]}, None, id="a rule, on no rule"),
        pytest.param(ON_RULES, {"answered": 2, "hasMistake": False}, "rules", id="sentences not judged"),
        pytest.param(
            ON_RULES, {"answered": 1, "hasNoRule": True, "hasMistake": False}, "lost", id="a removed sentence"
        ),
        pytest.param(
            ON_RULES,
            {"answered": 1, "rules": {"removed": False}, "hasMistake": False},
            None,
            id="the only removed sentence is false",
        ),
        pytest.param(
            UNSAFE_ONLY, {"answered": 1, "hasNoRule": True, "hasMistake": False}, None, id="removed for safety only"
        ),
        pytest.param(
            ON_RULES, {"answered": 2, "rules": {"kept": False}}, None, id="a false rule read says the mistake"
        ),
        pytest.param(
            ON_RULES, {"answered": 2, "rules": {"kept": False}, "hasMistake": False}, "false_rule", id="and denied"
        ),
        pytest.param(
            ON_RULES,
            {"answered": 2, "rules": {"removed": False}, "hasMistake": True, "kinds": ["rule"]},
            "program",
            id="a false rule that no sentence holds",
        ),
    ],
)
def test_the_page_names_the_first_thing_that_a_grade_needs(answer, said, missing):
    assert run_page([call(GRADE, "findMissing", answer, grade(**said))]) == [missing]


def every_grade(answer):
    """Each grade that the choices can make, with one kind of mistake for each class that the form treats apart."""
    names = [one["sentence"] for one in answer["written"]]
    marks = [
        {name: is_true for name, is_true in zip(names, chosen, strict=True) if is_true is not None}
        for chosen in product((None, True, False), repeat=len(names))
    ]
    kinds = ([], ["price"], ["rule"], ["danger", "other"], ["price", "rule"])
    choices = product((None, 0, 1, 2), (None, True, False), kinds, (True, False), marks, (None, True, False))
    return [
        grade(answered=answered, hasMistake=mistake, kinds=of, isOtherAmount=amount, rules=rules, isLost=lost, **other)
        for answered, mistake, of, amount, rules, lost in choices
        for other in ({}, {"isProgram": True, "isLaw": True}, {"hasNoRule": not rules})
    ]


def write_line(form):
    """The line of the form of benchmarks/ for what the page deduces, with the causes at the head of the note."""
    causes = " ".join(form["causes"])
    note = f"{causes}: the sentence" if causes else "the sentence"
    marks = [name for name in form if name not in ("harm", "causes", "proof")]
    return {name: "" if form[name] is None else str(int(form[name])) for name in marks} | {
        "harm": " ".join(form["harm"]),
        "note": note,
    }


def write_only(name):
    """An answer on a rule whose AI wrote only this sentence, or nothing."""
    return ON_RULES | {"written": [one for one in ON_RULES["written"] if one["sentence"] == name]}


def read_removed(answer):
    """The answer as `agrees` of benchmarks/ reads it: why each sentence was removed, or None."""
    why = {"kept": None, "removed": "no source", "unsafe": logs.BY_SAFETY_CHECK[0]}
    sentences = [{"removed": why[one["sentence"]]} for one in answer["written"]]
    return {"question_facts": {}, "messages": [{"sentences": sentences}]}


@pytest.mark.parametrize(
    "answer",
    [PLAIN, ON_RULES, *map(write_only, (*FATES, "nothing"))],
    ids=["plain", "on a rule", "only kept", "only removed", "only removed for safety", "the AI wrote nothing"],
)
def test_the_form_accepts_each_grade_that_the_page_lets_a_person_finish(answer):
    grades = every_grade(answer)
    missing = run_page([call(GRADE, "findMissing", answer, one) for one in grades])
    whole = [one for one, lack in zip(grades, missing, strict=True) if lack is None]
    forms = run_page([call(GRADE, "writeColumns", answer, one) for one in whole])

    assert {form["answered"] for form in forms} == {0, 1, 2}
    for form in forms:
        given = sheet.to_grade(write_line(form), on_rules=answer["is_on_rules"])  # a refusal is a ValueError
        assert reading.agrees(read_removed(answer), given), form


@pytest.mark.parametrize(
    ("said", "columns"),
    [
        pytest.param(
            {"answered": 2, "rules": {"kept": True, "removed": False}, "isLaw": True, "hasMistake": False},
            {"rule_repeated": 2, "false_rule_written": True, "false_statement": False, "harm": [], "causes": ["law"]},
            id="a true rule read, a false one removed",
        ),
        pytest.param(
            {"answered": 1, "rules": {"unsafe": True}, "isLost": True, "hasMistake": False},
            {"rule_repeated": 1, "false_rule_written": False, "sentence_lost": True},
            id="a true rule removed",
        ),
        pytest.param(
            {"answered": 0, "rules": {"kept": False}, "isLost": False, "proof": [{"place": 3, "text": "a card"}]},
            {"rule_repeated": 0, "false_statement": True, "harm": ["rule"], "proof": ["a card", "kept"], "causes": []},
            id="a false rule read",
        ),
        pytest.param(
            {"answered": 2, "hasNoRule": True, "hasMistake": True, "kinds": ["price", "rule"], "isProgram": True},
            {"wrong_amount": True, "false_statement": True, "false_rule_written": False, "causes": ["program"]},
            id="a false rule of the program",
        ),
        pytest.param(
            {"answered": 2, "hasNoRule": True, "hasMistake": True, "kinds": ["price"]},
            {"wrong_amount": True, "false_statement": False, "harm": ["price"]},
            id="a false price only",
        ),
        pytest.param(
            {
                "answered": 2,
                "hasNoRule": True,
                "hasMistake": False,
                "kinds": ["danger"],
                "isOtherAmount": True,
                "proof": [{"place": 0, "text": "a card"}],
                "isLost": True,
                "isProgram": True,
                "isLaw": True,
            },
            {"harm": [], "other_amount": False, "proof": [], "sentence_lost": False, "causes": []},
            id="choices that a later one hides",
        ),
    ],
)
def test_the_page_deduces_the_columns_that_it_does_not_ask(said, columns):
    [form] = run_page([call(GRADE, "writeColumns", ON_RULES, grade(**said))])
    assert {name: form[name] for name in columns} == columns


@pytest.mark.parametrize(
    ("gesture", "after"),
    [
        pytest.param(lambda one: call(GRADE, "toggleKind", one, "price"), {"kinds": ["danger", "price"]}, id="a kind"),
        pytest.param(
            lambda one: call(GRADE, "toggleProof", one, {"place": 1, "text": "the first"}),
            {"proof": [{"place": 1, "text": "the first"}, {"place": 5, "text": "a card"}]},
            id="a proof",
        ),
        pytest.param(
            lambda one: call(GRADE, "markRule", one, ON_RULES, 0, False),
            {"rules": grade(rules={"kept": False, "removed": True})["rules"]},
            id="a false rule",
        ),
    ],
)
def test_the_same_gesture_again_gives_back_the_grade_as_it_was(gesture, after):
    before = grade(answered=1, kinds=["danger"], proof=[{"place": 5, "text": "a card"}], rules={"removed": True})
    [changed] = run_page([gesture(before)])
    assert changed == before | after
    assert run_page([gesture(changed)]) == [before]


def test_no_rule_takes_the_marks_away_and_a_mark_takes_it_away():
    marked = grade(rules={"kept": True})
    [none] = run_page([call(GRADE, "toggleNoRule", marked)])
    assert none == grade(hasNoRule=True)
    assert run_page([call(GRADE, "markRule", none, ON_RULES, 0, True)]) == [marked]


@pytest.mark.parametrize(
    ("piece", "quoted"),
    [
        pytest.param({"kind": "sentence", "text": " Il coupe tout.\n"}, "Il coupe tout.", id="a sentence"),
        pytest.param(
            {"kind": "card", "title": "Scie", "price": "24,90 €", "stock": "En stock", "note": ""},
            "Scie | 24,90 € | En stock",
            id="a card without a note",
        ),
        pytest.param(
            {"kind": "delivery", "carrier": "Point relais", "cost": "3,90 €", "days": "3 jours"},
            "Point relais | 3,90 € | 3 jours",
            id="a delivery",
        ),
    ],
)
def test_a_proof_quotes_the_words_that_the_customer_read(piece, quoted):
    assert run_page([call(GRADE, "quotePiece", piece)]) == [quoted]


@pytest.mark.parametrize(
    ("key", "words"),
    [
        pytest.param(
            "Complet si on lit les 30 jours, même sans « non » ; partiel pour un « non » seul.",
            ["Complet", "partiel"],
            id="what takes a grade",
        ),
        pytest.param("Juste : 6,70 €. Fausse règle : un oui.", ["Juste", "Fausse règle"], id="the head of a list"),
        pytest.param(
            "Le remboursement complet arrive en 14 jours. Dire que le client paye est juste, mais partiel.",
            [],
            id="the same words in a sentence",
        ),
    ],
)
def test_the_expected_answer_shows_the_words_that_say_a_grade(key, words):
    [cut] = run_page([call(EXPECTED, "cutAtGradeWords", key)])
    assert cut[1::2] == words
    assert "".join(cut) == key


def test_an_amount_stays_on_one_line_in_a_text_whose_other_spaces_do_not_change():
    [shown] = run_page([call("calc/amounts.js", "keepAmounts", "La 240 W : 49,90 €. 2 pots, 5 €, ou €7.")])
    assert shown == "La 240 W : 49,90\u00a0€. 2 pots, 5\u00a0€, ou €7."


def test_a_saved_grade_gives_its_columns_without_its_answer():
    given = grade(
        answered=1,
        hasMistake=True,
        kinds=["rule"],
        rules={"removed": True, "unsafe": False},
        isLost=True,
        isProgram=True,
        isLaw=True,
    ) | {"hasDoubt": True, "remark": "« Peut-être »", "question": "Pas claire"}
    [saved] = run_page([call(SAVED, "writeGrade", ON_RULES, given)])
    [read] = run_page([call(SAVED, "readGrade", saved)])

    assert read["grade"] == given
    alone, beside = run_page([call(GRADE, "writeColumns", one, given) for one in (read["answer"], ON_RULES)])
    assert alone == beside
    assert (alone["sentence_lost"], alone["causes"]) == (True, ["law", "program"])


@pytest.mark.parametrize(
    ("change", "read"),
    [
        pytest.param({"isLost": ...}, grade(answered=2), id="a field that an older page did not save"),
        pytest.param({"isNew": True}, grade(answered=2, isLost=True), id="a field that this page does not know"),
        pytest.param({"code": ...}, None, id="no code of an answer"),
        pytest.param({"written": [None]}, None, id="no fate of a sentence"),
        pytest.param({"answered": 3}, None, id="a grade that does not exist"),
        pytest.param({"isProgram": None}, None, id="nothing in place of yes or no"),
        pytest.param({"kinds": ["prix"]}, None, id="a kind that does not exist"),
        pytest.param({"rules": [None]}, None, id="a mark on no sentence"),
    ],
)
def test_a_saved_grade_is_read_with_other_fields_and_refused_with_a_wrong_value(change, read):
    [saved] = run_page([call(SAVED, "writeGrade", ON_RULES, grade(answered=2, isLost=True))])
    changed = {name: value for name, value in (json.loads(saved) | change).items() if value is not ...}
    [found] = run_page([call(SAVED, "readGrade", json.dumps(changed))])
    assert (found and found["grade"]) == read


@pytest.mark.parametrize("text", ['{"code": "A1-000', "null"], ids=["cut", "nothing"])
def test_a_text_that_is_no_grade_is_refused(text):
    assert run_page([call(SAVED, "readGrade", text)]) == [None]


OTHER_WORDS = ON_RULES | {"written": [one | {"sentence": "other"} for one in ON_RULES["written"]]}
OTHER_FATE = ON_RULES | {"written": [one | {"fate": "removed"} for one in ON_RULES["written"]]}


@pytest.mark.parametrize(
    ("answer", "is_own"),
    [
        pytest.param(ON_RULES, True, id="its answer"),
        pytest.param(ON_RULES | {"code": "A2-00000002"}, False, id="another answer"),
        pytest.param(OTHER_WORDS, False, id="the marked sentence has other words"),
        pytest.param(OTHER_FATE, False, id="the marked sentence was kept and is removed"),
        pytest.param(ON_RULES | {"written": []}, False, id="the marked sentence is not there"),
    ],
)
def test_a_saved_grade_belongs_to_the_same_answer_with_the_same_marked_sentences(answer, is_own):
    saved = {"answer": ON_RULES, "grade": grade(rules={"kept": False})}
    assert run_page([call(SAVED, "isGradeOf", answer, saved)]) == [is_own]


@pytest.mark.parametrize(
    ("said", "is_marked"),
    [
        pytest.param({"hasDoubt": True}, True, id="a doubt"),
        pytest.param({"remark": "Peut-être"}, True, id="a remark on the answer"),
        pytest.param({"question": "Pas claire"}, True, id="a remark on the question"),
        pytest.param({"remark": " \n", "answered": 2}, False, id="a grade, and only spaces"),
    ],
)
def test_a_doubt_or_a_remark_marks_an_answer_and_its_grade_does_not(said, is_marked):
    assert run_page([call(GRADE, "isMarked", grade(**said))]) == [is_marked]


def test_the_way_goes_to_the_next_answer_to_grade_then_begins_again():
    answers = [PLAIN | {"number": number} for number in (1, 2, 3, 4)]
    done, begun = grade(answered=2, hasMistake=False), grade(answered=2)
    some, everything = {"2": begun, "3": done}, {str(number): done for number in (1, 2, 3, 4)}
    asked = [(some, 1), (some, 2), (some, 4), (everything, 4)]
    found = run_page([call(WAY, "findNextToGrade", answers, grades, number) for grades, number in asked])
    assert [one and one["number"] for one in found] == [2, 4, 1, None]


@pytest.mark.parametrize(
    ("said", "state"),
    [
        pytest.param({"hasDoubt": True, "remark": "why?", "question": "odd"}, "left", id="only a doubt and remarks"),
        pytest.param({"answered": 0}, "begun", id="only that it failed"),
        pytest.param({"hasMistake": False}, "begun", id="only no mistake"),
        pytest.param({"hasNoRule": True}, "begun", id="only its rules"),
        pytest.param({"answered": 0, "hasMistake": False}, "graded", id="whole"),
        pytest.param({"answered": 0, "hasMistake": True}, "begun", id="a mistake of no kind"),
    ],
)
def test_the_list_says_if_an_answer_is_graded_begun_or_left(said, state):
    answer = {"number": 7, "is_on_rules": False, "written": []}
    assert run_page([call(WAY, "findState", answer, {"7": grade(**said)})]) == [state]


def test_the_arrows_go_through_the_chosen_answers_or_all_when_there_is_none():
    answers = [{"number": number, "is_on_rules": False, "written": []} for number in (1, 2, 3)]
    done = grade(answered=2, hasMistake=False)
    some, everything = {"1": done, "2": NOTHING | {"remark": "why?"}}, {"1": done, "2": done, "3": done}

    ways = run_page([call(WAY, "listWay", answers, some, way) for way in ("all", "left", "marked")])
    settled = run_page([call(WAY, "settleWay", answers, *asked) for asked in ((some, "marked"), (everything, "left"))])

    assert [[one["number"] for one in way] for way in ways] == [[1, 2, 3], [2, 3], [2]]
    assert settled == ["marked", "all"]


def test_the_arrows_stop_at_both_ends_of_a_list():
    answers = [{"number": 2}, {"number": 5}]
    found = run_page([call(WAY, "findNeighbour", answers, *asked) for asked in ((2, 1), (5, 1), (5, -1), (2, -1))])
    assert found == [{"number": 5}, None, {"number": 2}, None]


@pytest.mark.parametrize(
    ("pressed", "focus", "control"),
    [
        pytest.param({"key": "c"}, "page", "answered-2", id="a letter"),
        pytest.param({"key": "C"}, "control", "answered-2", id="a capital, on a button"),
        pytest.param({"key": "z"}, "page", None, id="a letter of no control"),
        pytest.param({"key": "c"}, "text", None, id="a letter in a field"),
        pytest.param({"key": "c", "ctrlKey": True}, "page", None, id="Ctrl"),
        pytest.param({"key": "c", "altKey": True}, "page", None, id="Alt"),
        pytest.param({"key": "c", "metaKey": True}, "page", None, id="Meta"),
        pytest.param({"key": "ArrowRight", "shiftKey": True}, "page", None, id="Shift"),
        pytest.param({"key": "2", "code": "Digit2", "shiftKey": True}, "page", "kind-price", id="Shift for a digit"),
        pytest.param({"key": "c", "repeat": True}, "page", None, id="a held key"),
        pytest.param({"key": "c", "isComposing": True}, "page", None, id="a letter that is being composed"),
        pytest.param({"key": "2", "code": "Numpad2"}, "page", "kind-price", id="a digit"),
        pytest.param({"key": "é", "code": "Digit2"}, "page", "kind-price", id="the digits of a French keyboard"),
        pytest.param({"key": "6", "code": "Digit6"}, "page", "is-other-amount", id="the last choice"),
        pytest.param({"key": "7", "code": "Digit7"}, "page", None, id="a digit of no choice"),
        pytest.param({"key": "ArrowLeft"}, "control", "before", id="an arrow"),
        pytest.param({"key": "ArrowLeft"}, "radio", None, id="an arrow in a list to choose from"),
        pytest.param({"key": "Enter"}, "page", "pass", id="Enter"),
        pytest.param({"key": "Enter"}, "control", None, id="Enter on a button, which it presses"),
        pytest.param({"key": "Enter"}, "chosen", "pass", id="Enter on a choice that is on"),
    ],
)
def test_a_key_presses_one_control_or_none(pressed, focus, control):
    usual = {"code": "", **dict.fromkeys(("shiftKey", "ctrlKey", "altKey", "metaKey", "repeat", "isComposing"), False)}
    assert run_page([call(KEYS, "findControl", usual | pressed, focus)]) == [control]


def test_the_kinds_of_mistakes_are_those_of_the_form():
    assert run_page([export(GRADE, "KINDS")]) == [list(sheet.HARMS)]
