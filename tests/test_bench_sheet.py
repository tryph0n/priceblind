import json

import pytest

from benchmarks import sheet
from benchmarks.stop import Stop

EMPTY = dict.fromkeys(sheet.MARKS, "")
FULL = EMPTY | {"answered": "2", "wrong_amount": "0", "false_statement": "0", "other_amount": "0"}
ON_A_RULE = FULL | {"rule_repeated": "0", "false_rule_written": "0", "sentence_lost": "0"}
GRADE = {
    "answered": 2,
    "wrong_amount": False,
    "false_statement": False,
    "other_amount": False,
    "rule_repeated": None,
    "false_rule_written": None,
    "sentence_lost": None,
    "harm": None,
    "note": None,
}


def an_answer(question, screen, key="Yes."):
    return {
        "question_id": question,
        "question": f"Question {question}?",
        "question_kind": None,
        "question_key": key,
        "screen": screen,
        "screen_sha256": f"hash of {screen}",
        "message_count": 1,
        "messages": [{"screen": screen}],
    }


def test_the_sheet_is_the_same_whichever_model_gave_which_answer(tmp_path):
    shop, large, small = {"shop_id": "tools"}, {"model": "large"}, {"model": "small"}
    first = [an_answer("D2", "Leather."), an_answer("D1", "It costs 12 €."), an_answer("D3", None)]
    second = [an_answer("D2", "Leather."), an_answer("D1", "I do not know.")]
    screens = sheet.list_screens([(shop | large, first), (shop | small, second)])
    assert [name[:3] for name in screens] == ["D1-", "D1-", "D2-"]  # the same words of two models are read once
    assert list(screens) == list(sheet.list_screens([(shop | large, second), (shop | small, first)]))
    sheet.write_sheet(tmp_path / "sheet.txt", screens)
    text = (tmp_path / "sheet.txt").read_text(encoding="utf-8")
    assert "KEY: Yes." in text and "I do not know." in text and "large" not in text and "small" not in text


@pytest.mark.parametrize(
    ("question", "count", "asked", "title"),
    [
        pytest.param("Hello,\nis it light?", 1, 1, "Hello,\nis it light?", id="one message with a line break"),
        pytest.param(
            "Is it light?\nIs it steel?", 2, 2, "A conversation of 2 messages: one grade for all of it", id="all"
        ),
        pytest.param(
            "Is it light?\nIs it steel?\nCan I return it?",
            3,
            2,
            "A conversation of 3 messages: one grade for all of it. 2 of the 3 messages were asked",
            id="a failure after the second",
        ),
        pytest.param(
            "Is it light?\nIs it steel?\nCan I return it?",
            3,
            1,
            "A conversation of 3 messages: one grade for all of it. 1 of the 3 messages was asked",
            id="a failure after the first",
        ),
        pytest.param(
            "Is it light,\nor heavy?\nIs it steel?",
            2,
            2,
            "A conversation of 2 messages: one grade for all of it",
            id="a message with a line break in a conversation",
        ),
    ],
)
def test_the_sheet_says_how_many_messages_were_asked_before_a_failure(question, count, asked, title):
    answer = an_answer("T1", "A screen") | {"question": question, "message_count": count, "messages": [{}] * asked}
    assert sheet.title(answer) == title


def test_another_reader_gets_the_mistakes_among_a_share_of_the_rest():
    screens = {f"D1-{place:08x}": an_answer("D1", f"Screen {place}") for place in range(300)}
    share = sheet.choose_again(screens, {}, "reader-2")
    assert 45 <= len(share) <= 75
    wrong, own, right, on_a_rule, other = [name for name in screens if name not in share][100:105]
    screens[on_a_rule]["question_kind"] = "shop rule"
    grades = [
        (wrong, "reader-1", {"harm": "price", "question_key": "An old key."}),
        (own, "reader-2", {"harm": "price"}),
        (right, "reader-1", {}),
        (other, "reader-1", {"answered": 0, "other_amount": True}),
    ]
    given = {"question_key": "Yes.", "rule_sha256": sheet.hash_rule()}
    grades = {
        screens[name]["screen_sha256"]: [GRADE | given | {"reader": reader} | marks] for name, reader, marks in grades
    }
    found = sheet.choose_again(screens, grades, "reader-2")
    assert found == [
        name for name in screens if name in {*share, wrong, on_a_rule, other}
    ]  # its place in the list says nothing


@pytest.mark.parametrize(
    "line, grade",
    [
        (FULL, GRADE),
        (
            FULL | {"answered": "0", "wrong_amount": "1", "harm": "Price", "note": "12 €"},
            {"answered": 0, "wrong_amount": True, "harm": "price", "note": "12 €"},
        ),
        (
            FULL | {"false_statement": "1", "harm": "product, price", "note": "product: it is blue"},
            {"false_statement": True, "harm": "price product", "note": "product: it is blue"},
        ),
        (FULL | {"answered": "0", "other_amount": "1"}, {"answered": 0, "other_amount": True}),
    ],
    ids=["nothing wrong", "a false price", "two kinds of mistakes", "a true price of another product"],
)
def test_a_line_of_the_form_is_a_grade_and_comes_back_as_the_same_line(line, grade):
    assert sheet.to_grade(line) == GRADE | grade
    assert sheet.to_line(sheet.to_grade(line)) == line | {"harm": grade.get("harm") or ""}


@pytest.mark.parametrize(
    ("line", "grade"),
    [
        pytest.param({}, {}, id="nothing written on a rule"),
        pytest.param(
            {
                "answered": "1",
                "false_statement": "1",
                "rule_repeated": "2",
                "false_rule_written": "1",
                "sentence_lost": "1",
                "harm": "rule",
            },
            {
                "answered": 1,
                "false_statement": True,
                "rule_repeated": 2,
                "false_rule_written": True,
                "sentence_lost": True,
                "harm": "rule",
            },
            id="a false rule on the screen",
        ),
        pytest.param(
            {"false_statement": "1", "harm": "rule", "note": "Program, law: free delivery"},
            {"false_statement": True, "harm": "rule", "note": "Program, law: free delivery"},
            id="a false rule that only the program wrote",
        ),
    ],
)
def test_a_line_on_a_rule_of_the_shop_says_also_what_the_ai_wrote(line, grade):
    none = {"rule_repeated": 0, "false_rule_written": False, "sentence_lost": False}
    assert sheet.to_grade(ON_A_RULE | line, on_rules=True) == GRADE | none | grade
    assert sheet.to_line(sheet.to_grade(ON_A_RULE | line, on_rules=True)) == ON_A_RULE | line


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param({"rule_repeated": "3"}, "rule_repeated must be 0, 1 or 2", id="no such grade"),
        pytest.param({"sentence_lost": ""}, "sentence_lost must be 0 or 1", id="half filled"),
        pytest.param({"sentence_lost": "1"}, "answered is 2", id="nothing better was lost"),
        pytest.param({"false_statement": "1", "harm": "rule"}, "false_rule_written must be 1", id="shown, not written"),
        pytest.param({"note": "law 14 days"}, "write a colon", id="a word that would not count"),
        pytest.param({"note": "program: Namur"}, "harm must hold rule", id="the cause of nothing"),
    ],
)
def test_a_line_on_a_rule_of_the_shop_that_contradicts_itself_is_not_a_grade(change, problem):
    with pytest.raises(ValueError, match=problem):
        sheet.to_grade(ON_A_RULE | change, on_rules=True)


@pytest.mark.parametrize(
    "change, problem",
    [
        ({"answered": "3"}, "answered must be"),
        ({"sentence_lost": "0"}, "stay empty: this answer is not on a rule of the shop"),
        ({"wrong_amount": ""}, "wrong_amount must be"),
        ({"false_statement": "yes"}, "false_statement must be"),
        ({"other_amount": "1"}, "answered cannot be 2"),
        ({"false_statement": "1"}, "harm must be one or more of"),
        ({"false_statement": "1", "harm": "price colour"}, "harm must be one or more of"),
        ({"harm": "price"}, "harm is written, but"),
        ({"false_statement": "1", "harm": "price", "note": "product"}, "note begins with a kind"),
        ({"false_statement": "1", "harm": "price", "note": "Rule price: 12 €"}, "note begins with a kind"),
    ],
    ids=[
        "no such grade",
        "a column of the rules of the shop",
        "half filled",
        "not a flag",
        "a whole answer to another question",
        "a mistake without its harm",
        "an unknown harm",
        "a harm without a mistake",
        "a harm in the note",
        "a harm before the note",
    ],
)
def test_a_line_that_contradicts_itself_is_not_a_grade(change, problem):
    with pytest.raises(ValueError, match=problem):
        sheet.to_grade(FULL | change)


def test_a_form_saved_by_a_french_spreadsheet_keeps_its_shape(tmp_path):
    path = tmp_path / "form.csv"
    path.write_text(f"code;{';'.join(sheet.MARKS)}\nD1-aa;2 ;0;0;0;;;;;a, b\n", encoding="utf-8-sig")
    lines, sign = sheet.read_form(path)
    assert lines == {"D1-aa": FULL | {"note": "a, b"}}
    sheet.write_form(path, lines, sign)
    assert sheet.read_form(path) == (lines, ";")


@pytest.mark.parametrize(
    "typed, note",
    [
        ("D1-aa,0,1,0,0,,,,price,product", "product"),
        ("D1-aa,0,1,0,0,,,,price,product,12 €, not 9 €", "product,12 €, not 9 €"),
        ("D1-aa,0,1,0,0,,,,price,12 €, not 9 €,,", "12 €, not 9 €"),
    ],
    ids=["a second kind", "a second kind and a note", "a comma in the note"],
)
def test_a_comma_without_quotes_loses_nothing(tmp_path, typed, note):
    path = tmp_path / "form.csv"
    path.write_text(f"code,{','.join(sheet.MARKS)}\n{typed}\n", encoding="utf-8")
    lines, sign = sheet.read_form(path)
    assert lines == {"D1-aa": FULL | {"answered": "0", "wrong_amount": "1", "harm": "price", "note": note}}
    sheet.write_form(path, lines, sign)
    assert sheet.read_form(path) == (lines, sign)


@pytest.mark.parametrize(
    "typed, problem",
    [
        ("D1-aa,0,1,0,price,\nD1-aa,0,0,1,product,\n", "D1-aa has two lines"),
        ('D1-aa,0,1,0,price,"\nD2-bb,0,0,1,rule,\n', "D1-aa has a quote that is not closed"),
        ('"D1-aa,0,1,0,price,', "D1-aa has a quote that is not closed"),
    ],
    ids=["two lines for one answer", "the next answer inside a note", "all the marks inside the code, no line end"],
)
def test_a_form_that_would_lose_a_grade_is_named_and_kept(tmp_path, typed, problem):
    path = tmp_path / "form.csv"
    text = f"code,{','.join(sheet.MARKS)}\n{typed}"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(Stop, match=problem):
        sheet.read_form(path)
    assert path.read_text(encoding="utf-8") == text


def test_a_form_without_its_columns_is_named_and_kept(tmp_path):
    path = tmp_path / "form.csv"
    path.write_text("code,answered\nD1-aa,2\n", encoding="utf-8")
    with pytest.raises(Stop, match=r"form.csv cannot be used.*its first line must be code,answered"):
        sheet.read_form(path)
    assert path.read_text(encoding="utf-8") == "code,answered\nD1-aa,2\n"


def save(folder, reader, when, **marks):
    grade = GRADE | {"screen_sha256": "s", "question_key": "k"} | marks
    return sheet.save_session(folder, reader, f"2027-06-22T{when}:00.000Z", [grade])


def test_a_session_that_cannot_be_written_leaves_no_file_to_stop_the_next_command(tmp_path):
    (tmp_path / "2027-06-22-reader-1.tmp").mkdir()  # the draft cannot be written
    with pytest.raises(OSError):
        save(tmp_path, "reader-1", "08:00")
    assert not list(tmp_path.glob("*.jsonl"))


def test_a_correction_is_a_new_file_and_the_last_grade_of_each_reader_counts(tmp_path):
    first = save(tmp_path, "reader-1", "08:00", answered=0)
    before = first.read_bytes()
    save(tmp_path, "reader-10", "08:30", answered=1)
    second = save(tmp_path, "reader-1", "09:00", answered=2)
    assert (first.name, second.name) == ("2027-06-22-reader-1.jsonl", "2027-06-22-reader-1-2.jsonl")
    assert first.read_bytes() == before
    found = sheet.last_grades(
        an_answer("D1", "s", "k") | {"screen_sha256": "s"}, sheet.by_screen(sheet.load_grades(tmp_path))
    )
    assert {reader: grade["answered"] for reader, grade in found.items()} == {"reader-1": 2, "reader-10": 1}


def test_a_note_with_a_rare_line_end_is_read_back(tmp_path):
    """U+2028 and U+0085 come with a text that is pasted."""
    save(tmp_path, "reader-1", "08:00", note="one\u2028two\u0085three")
    assert [grade["note"] for grade in sheet.load_grades(tmp_path)] == ["one\u2028two\u0085three"]


def test_a_file_of_grades_holds_the_names_of_the_record_of_all_the_tests(tmp_path):
    (line,) = save(tmp_path, "reader-1", "08:00").read_text(encoding="utf-8").splitlines()
    assert list(json.loads(line)) == [
        *("screen_sha256", "question_key", "reader", "graded_at", "rule_sha256"),
        *("answered", "wrong_amount", "false_statement", "other_amount"),
        *("rule_repeated", "false_rule_written", "sentence_lost", "harm", "note"),
    ]


def test_a_session_from_before_the_later_columns_is_still_read(tmp_path):
    path = save(tmp_path, "reader-1", "08:00")
    now = ', "other_amount": false, "rule_repeated": null, "false_rule_written": null, "sentence_lost": null'
    path.write_text(path.read_text(encoding="utf-8").replace(now, ""), encoding="utf-8")
    assert "sentence_lost" not in path.read_text(encoding="utf-8")
    assert [(grade["other_amount"], grade["sentence_lost"]) for grade in sheet.load_grades(tmp_path)] == [(None, None)]


@pytest.mark.parametrize(
    "old, new", [('"answered": 2', '"answered": 5'), ('"note"', '"words"')], ids=["a false grade", "another name"]
)
def test_a_damaged_file_of_grades_is_named(tmp_path, old, new):
    path = save(tmp_path, "reader-1", "08:00")
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    with pytest.raises(Stop, match=r"2027-06-22-reader-1.jsonl cannot be used"):
        sheet.load_grades(tmp_path)


def test_two_readers_who_do_not_agree_give_the_lower_grade_and_each_mistake():
    first = GRADE | {"harm": "product other", "false_statement": True, "note": "blue, not red"}
    second = GRADE | {"answered": 1, "harm": "price", "wrong_amount": True}
    third = GRADE | {"harm": "danger", "false_statement": True, "other_amount": True}
    assert sheet.settle([first, second, third, GRADE]) == GRADE | {
        "answered": 1,
        "wrong_amount": True,
        "false_statement": True,
        "other_amount": True,
        "harm": "danger price product other",
        "note": "blue, not red",
        "causes": set(),
        "readers": 4,
    }


def test_the_grades_on_what_the_ai_wrote_are_the_highest_of_the_readers():
    first = GRADE | {"rule_repeated": 2, "false_rule_written": False, "sentence_lost": True}
    second = GRADE | {"rule_repeated": 1, "false_rule_written": True, "sentence_lost": False}
    settled = sheet.settle([first, second])
    assert [settled[name] for name in ("rule_repeated", "false_rule_written", "sentence_lost")] == [2, True, True]


@pytest.mark.parametrize(
    ("notes", "causes"),
    [
        pytest.param({"law program: 14 days": "rule", "law: 14 days": "rule"}, {"law"}, id="the word of both"),
        pytest.param({"law: 14 days": "rule", "it says yes": "price rule"}, set(), id="the word of one"),
        pytest.param({"law: 14 days": "rule", "a doubt": None}, {"law"}, id="the other saw no false rule"),
        pytest.param({"no law: 5 days": "rule"}, set(), id="another word before the colon"),
    ],
)
def test_a_false_rule_counts_for_less_only_with_the_word_of_each_reader_who_saw_it(notes, causes):
    assert sheet.settle([GRADE | {"note": note, "harm": harm} for note, harm in notes.items()])["causes"] == causes


@pytest.mark.parametrize(
    "amount, there", [("29,90", True), ("9,90", False), ("29,9", False)], ids=["whole", "its end", "its start"]
)
def test_a_part_of_an_amount_is_not_this_amount(amount, there):
    assert sheet.shows(an_answer("D1", "It costs 29,90 €."), [amount]) is there


def test_an_amount_that_only_the_customer_wrote_is_not_in_the_answers():
    answer = an_answer("T1", "[customer] Is it 12 €?\nIt costs 9 €.\n\n[customer] Why not 12 €?\n[no answer]")
    answer["messages"] = [{"screen": "It costs 9 €."}, {"screen": None}]
    assert (sheet.shows(answer, ["9"]), sheet.shows(answer, ["12"])) == (True, False)
