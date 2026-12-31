"""The grades that a person copied from the page, put in the form that benchmarks.grade reads."""

import json
import os
import re
import unicodedata

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
from test_bench_grade import BITS, NO_IDEA, ON_A_RULE, QUESTIONS

from benchmarks import fill_form, grading_set, sheet, shops
from benchmarks.stop import Stop

folder, answered, command = grading.folder, grading.answered, grading.command

RULE_WORDS = "règle_vraie=retirée règle_fausse=oui phrase_perdue=oui"
GOOD = f"""Notes priceblind, format 1
lot=5c1e09ab règle=3fa92b10 notées=2 total=5
1 B31-cdc01b12 complète erreurs=aucune
3 S33-c7c011a0 partielle erreurs=règle {RULE_WORDS} cause=loi doute=oui preuve="un\\nmot" note="deux"
4 S32-99658c2e à_noter question="Pas claire"
à_finir 4
à_noter 2,4-5
fin 2
"""
SENTENCES = [(NO_IDEA, None), ("In 5 days.", "a rule of the shop")]


@pytest.fixture
def series(folder, answered, monkeypatch):
    """A series of three answers, one on a rule of the shop, in a shop of this repository."""
    monkeypatch.setattr(shops, "HERE", folder)
    (folder / "tools/questions.json").write_text(json.dumps([*QUESTIONS, ON_A_RULE]), encoding="utf-8")
    answered("morning", "small", BITS, NO_IDEA, (NO_IDEA, SENTENCES))
    return grading_set.make_set(grading_set.read_runs(folder / "runs", "morning"))


def copied(found, **said):
    """The text of the page for these answers, by id of question: D2="complète erreurs=aucune"."""
    by_id = {grading_set.read_question_id(one.code): one for one in found.answers}
    lines = {by_id[name].number: f"{by_id[name].number} {by_id[name].code} {words}" for name, words in said.items()}
    graded = {number for number, line in lines.items() if " à_noter" not in line}
    left = sorted(set(range(1, len(found.answers) + 1)) - graded)
    begun = sorted(number for number in lines if number not in graded)
    tail = [f"à_finir {','.join(map(str, begun))}".strip(), f"à_noter {','.join(map(str, left))}".strip()]
    head = [
        fill_form.FIRST_LINE,
        f"lot={found.code} règle={found.rule} notées={len(graded)} total={len(found.answers)}",
    ]
    return "\n".join([*head, *(lines[number] for number in sorted(lines)), *tail, f"fin {len(graded)}"]) + "\n"


@pytest.fixture
def fill_in(folder, command, capsys):
    """Type the command with this text. Return its exit status and what it displays."""

    def type_it(text, monkeypatch, reader="1"):
        (folder / "copied.txt").write_bytes(text.encode("utf-8"))
        words = ["fill_form", "morning", str(folder / "copied.txt"), "--reader", reader]
        monkeypatch.setattr("sys.argv", [*words, "--runs", str(folder / "runs"), "--grades", str(folder / "grades")])
        try:
            fill_form.main()
        except SystemExit as end:
            return end.code, capsys.readouterr().out
        return None, capsys.readouterr().out

    return type_it


def the_form(folder):
    return folder / f"grades/sheets/reader-1-{sheet.hash_rule()[:8]}.csv"


def test_the_grades_of_a_text_land_on_the_answers_that_benchmarks_grade_keeps_for_their_codes(
    series, fill_in, command, folder, monkeypatch
):
    text = copied(
        series,
        D2="complète erreurs=aucune",
        D1='partielle erreurs=prix+produit prix_d_autre_chose=oui doute=oui preuve="12 € is not a price"',
        R1="ratée erreurs=règle règle_vraie=retirée règle_fausse=oui phrase_perdue=oui cause=loi",
    )
    status, shown = fill_in(text, monkeypatch)
    assert status is None and "3 answers put in" in shown
    assert not re.search("small|large|Small|Large|Example|maker", shown)
    assert "Then type: uv run --group bench python -m benchmarks.grade morning --reader 1" in shown
    assert f"--shops {folder / 'tools'}" in shown
    assert "3 grades kept" in command("morning", "--reader", "1")[1]
    by_screen = {one.answer["screen_sha256"]: one for one in series.answers}
    kept = {
        grading_set.read_question_id(by_screen[grade["screen_sha256"]].code): grade
        for grade in sheet.load_grades(folder / "grades")
    }
    assert (kept["D2"]["answered"], kept["D2"]["harm"], kept["D2"]["note"]) == (2, None, None)
    assert (kept["D1"]["answered"], kept["D1"]["harm"], kept["D1"]["other_amount"]) == (1, "price product", True)
    assert kept["D1"]["note"] == "doubt, proof: 12 € is not a price"
    assert {name: kept["R1"][name] for name in ("answered", "harm", "rule_repeated", "sentence_lost")} == {
        "answered": 0,
        "harm": "rule",
        "rule_repeated": 1,
        "sentence_lost": True,
    }
    assert kept["R1"]["note"] == "law:"


def test_a_second_text_replaces_the_lines_that_it_holds_and_keeps_the_others(series, fill_in, folder, monkeypatch):
    fill_in(copied(series, D2="complète erreurs=aucune", D1="complète erreurs=aucune"), monkeypatch)
    before = sheet.read_form(the_form(folder))[0]
    second = copied(
        series,
        D1="ratée erreurs=prix",
        D2='à_noter question="Pas claire" doute=oui note="à revoir"',
        R1="ratée erreurs=aucune règle_vraie=aucune règle_fausse=non phrase_perdue=non",
    )
    status, shown = fill_in(second, monkeypatch)
    after = sheet.read_form(the_form(folder))[0]
    by_id = {grading_set.read_question_id(one.code): one.code for one in series.answers}
    assert status is None
    assert after[by_id["D2"]] == before[by_id["D2"]]  # given as à_noter: unchanged
    assert (before[by_id["D1"]]["answered"], after[by_id["D1"]]["answered"]) == ("2", "0")
    assert after[by_id["D1"]]["harm"] == "price" and after[by_id["R1"]]["rule_repeated"] == "0"
    assert f"Remark on the question of 2 ({by_id['D2']}): Pas claire" in shown
    assert f"Doubt on 2 ({by_id['D2']}), which has no grade" in shown
    assert f"Remark on 2 ({by_id['D2']}), which has no grade: à revoir" in shown


@pytest.mark.parametrize(
    ("said", "problem"),
    [
        pytest.param(
            {"D2": "complète erreurs=aucune règle_vraie=aucune règle_fausse=non phrase_perdue=non"},
            "not on a rule",
            id="rule words",
        ),
        pytest.param({"R1": "complète erreurs=aucune"}, "needs règle_vraie", id="rule words missing"),
        pytest.param({"D2": "complète erreurs=aucune cause=loi"}, "not on a rule", id="cause without rule"),
        pytest.param(
            {"R1": "ratée erreurs=aucune règle_vraie=aucune règle_fausse=non phrase_perdue=non cause=loi"},
            "cause=loi is for a false rule",
            id="law without a false rule",
        ),
        pytest.param(
            {"R1": "ratée erreurs=règle règle_vraie=aucune règle_fausse=non phrase_perdue=non"},
            "false_rule_written must be 1. If only a line of the program is false, begin the note",
            id="refused by sheet, whole",
        ),
    ],
)
def test_a_line_that_the_form_cannot_hold_is_refused_with_its_line_and_the_form_stays(
    series, fill_in, folder, monkeypatch, said, problem
):
    fill_in(copied(series, D1="complète erreurs=aucune"), monkeypatch)
    kept = the_form(folder).read_bytes()
    status, _ = fill_in(copied(series, D1="ratée erreurs=prix", **said), monkeypatch)
    assert re.search(r"Line [0-9]+ \(answer [0-9]+, \S+\): ", status) and problem in status
    assert status.endswith("The form was not changed")
    assert ("In the text: answered 2 is complète" in status) == problem.startswith("false_rule_written")
    assert the_form(folder).read_bytes() == kept


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param(lambda text: re.sub("lot=[0-9a-f]{8}", "lot=00000000", text), "for the set 00000000", id="set"),
        pytest.param(
            lambda text: re.sub("règle=[0-9a-f]{8}", "règle=00000000", text), "and the rule 00000000", id="rule"
        ),
        pytest.param(
            lambda text: text.replace("total=3", "total=4").replace("à_noter 3", "à_noter 3-4"),
            "text says total=4, and the series has 3",
            id="total",
        ),
        pytest.param(
            lambda text: re.sub(r"(\n1 )(\S+)", r"\1D2-00000000", text), "is not in this series", id="unknown code"
        ),
        pytest.param(
            lambda text: re.sub(r"\n2 \S+", "\n2 " + re.search(r"\n1 (\S+)", text)[1], text),
            "is the one of number 1",
            id="code with another number",
        ),
    ],
)
def test_a_text_of_another_set_or_with_a_wrong_code_is_refused_with_its_reason_and_the_form_stays(
    series, fill_in, folder, monkeypatch, change, problem
):
    text = copied(series, D2="complète erreurs=aucune", D1="complète erreurs=aucune")
    status, _ = fill_in(change(text), monkeypatch)
    assert problem in status and status.endswith("The form was not changed") and not the_form(folder).exists()
    assert not re.search("small|large|maker|morning", status)


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        pytest.param("fin 2\n", "", "ends before the line fin", id="cut before fin"),
        pytest.param("fin 2", "fin 1", "Line 8: fin says 1", id="fin differs"),
        pytest.param("notées=2", "notées=3", "holds 2 graded lines", id="fewer lines than notées"),
        pytest.param("à_noter 2,4-5", "à_noter 2,4", "Line 7", id="left numbers wrong"),
        pytest.param(
            "4 S32-99658c2e à_noter",
            "3 S32-99658c2e à_noter",
            "Line 5 (answer 3, S32-99658c2e): the number 3 comes twice",
            id="number twice",
        ),
        pytest.param(
            "cause=loi", "cause=lois", "Line 4 (answer 3, S33-c7c011a0): cause=lois is not known", id="value not known"
        ),
        pytest.param(
            "doute=oui",
            "colère=oui",
            "Line 4 (answer 3, S33-c7c011a0): the word colère is not known",
            id="word not known",
        ),
        pytest.param(
            'note="deux"', "note=deux", "Line 4 (answer 3, S33-c7c011a0): note must be a text", id="text without quotes"
        ),
        pytest.param(
            "partielle", "moyenne", "Line 4 (answer 3, S33-c7c011a0): the grade must be", id="grade not known"
        ),
        pytest.param(
            "complète erreurs=aucune",
            "complète",
            "Line 3 (answer 1, B31-cdc01b12): erreurs is missing",
            id="mistakes missing",
        ),
        pytest.param(
            "erreurs=aucune",
            "erreurs=aucune+prix",
            "Line 3 (answer 1, B31-cdc01b12): erreurs=aucune+prix",
            id="no mistake and a kind",
        ),
        pytest.param(
            "à_noter question",
            "à_noter erreurs=aucune question",
            "Line 5 (answer 4, S32-99658c2e): the word erreurs is not known here",
            id="mistake without grade",
        ),
        pytest.param("\nà_finir", "\n\nà_finir", "Line 6", id="blank line"),
        pytest.param('"deux"', '"de\\u0000ux"', "holds a NUL sign", id="nul in a text"),
        pytest.param('"deux"', '"de\\ud83dux"', "a lone surrogate", id="half a sign in a text"),
        pytest.param(
            "fin 2\n",
            "fin 2\n1 B31-cdc01b12 complète erreurs=aucune\n",
            "Line 9: nothing may follow",
            id="line after the end",
        ),
        pytest.param("Notes priceblind, format 1", "Notes priceblind, format 2", "Line 1 must be", id="another format"),
    ],
)
def test_a_text_that_is_not_the_format_is_refused_with_its_line(old, new, problem):
    with pytest.raises(Stop, match=re.escape(problem)):
        fill_form.read_text(GOOD.replace(old, new))


@pytest.mark.parametrize(
    "variant",
    [
        pytest.param(lambda text: text.rstrip("\n"), id="no final line break"),
        pytest.param(lambda text: text.replace("\n", "\r\n"), id="windows line ends"),
        pytest.param(lambda text: text.replace("\n", "  \t\n"), id="spaces at the ends"),
        pytest.param(lambda text: "\ufeff" + text, id="byte order mark"),
        pytest.param(lambda text: text + "\n\n  \n", id="empty lines at the end"),
        pytest.param(lambda text: unicodedata.normalize("NFD", text), id="accents in two signs"),
    ],
)
def test_a_text_that_a_phone_or_windows_changed_in_these_ways_is_read_as_the_same(tmp_path, variant):
    path = tmp_path / "copied.txt"
    path.write_bytes(variant(GOOD).encode("utf-8"))
    notes = fill_form.read_text(fill_form.read_file(path))
    assert notes == fill_form.read_text(GOOD)
    assert [entry.number for entry in notes.entries] == [1, 3, 4]
    assert notes.entries[1].words["preuve"] == "un\nmot"


@pytest.mark.parametrize(
    ("words", "cause"),
    [
        pytest.param({"preuve": "price went up"}, set(), id="proof that begins with a kind"),
        pytest.param({"preuve": "law: 14 days"}, set(), id="proof that begins with a cause"),
        pytest.param({"note": "program: free", "preuve": "line one\nline two\r\nline three"}, set(), id="breaks"),
        pytest.param({"cause": "loi+programme", "preuve": "price"}, {"law", "program"}, id="causes and a proof"),
    ],
)
def test_the_words_of_a_person_in_a_note_add_no_cause_and_the_form_is_read_again(tmp_path, words, cause):
    entry = fill_form.Entry(
        3,
        1,
        "R1-00000000",
        "ratée",
        {"erreurs": "règle", "règle_vraie": "aucune", "règle_fausse": "oui", "phrase_perdue": "non"} | words,
    )
    line = fill_form.to_line(entry, on_rules=True)
    sheet.write_form(tmp_path / "form.csv", {"R1-00000000": line}, ",")
    again = sheet.read_form(tmp_path / "form.csv")[0]["R1-00000000"]
    assert again == line and "\n" not in line["note"]
    assert sheet.causes_of(line["note"]) == cause
    assert sheet.to_grade(again, on_rules=True)["harm"] == "rule"


def test_a_text_that_changes_a_grade_says_which_and_keeps_the_former_form_each_time(
    series, fill_in, folder, monkeypatch
):
    _, shown = fill_in(copied(series, D2="complète erreurs=aucune", D1="complète erreurs=aucune"), monkeypatch)
    assert "2 new, 0 the same, 0 changed" in shown and "former form" not in shown
    form = the_form(folder)
    first = form.read_bytes()
    _, shown = fill_in(copied(series, D2="complète erreurs=aucune", D1="partielle erreurs=prix"), monkeypatch)
    assert "0 new, 1 the same, 1 changed" in shown and "Changed: 1. The former form is kept in" in shown
    second = form.read_bytes()
    _, shown = fill_in(copied(series, D2="ratée erreurs=aucune", D1="partielle erreurs=prix"), monkeypatch)
    assert "Changed: 2." in shown
    before = sorted(form.parent.glob(f"{form.name}.before-*"))
    assert [path.read_bytes() for path in before] == [first, second]
    assert [path.name for path in form.parent.glob("*.csv")] == [form.name]  # no command reads a copy as a form


def test_a_grade_that_the_text_lists_as_not_graded_is_kept_and_said(series, fill_in, folder, monkeypatch):
    fill_in(copied(series, D2="complète erreurs=aucune", D1="complète erreurs=aucune"), monkeypatch)
    _, shown = fill_in(copied(series, D2="complète erreurs=aucune"), monkeypatch)
    assert "The text says not graded, and the form keeps a grade for: 1" in shown
    assert len(sheet.read_form(the_form(folder))[0]) == 2


def test_a_form_that_cannot_be_written_is_a_refusal_that_says_it_stays(series, fill_in, folder, monkeypatch):
    (folder / "grades").mkdir()
    (folder / "grades/sheets").write_text("a file where the folder of the forms goes", encoding="utf-8")
    status, _ = fill_in(copied(series, D2="complète erreurs=aucune"), monkeypatch)
    assert "cannot be written" in status and status.endswith("The form was not changed")


def test_a_series_of_a_shop_that_is_not_in_the_repository_is_refused_before_anything_is_written(
    series, fill_in, folder, monkeypatch, tmp_path_factory
):
    text = copied(series, D2="complète erreurs=aucune")
    monkeypatch.setattr(shops, "HERE", tmp_path_factory.mktemp("elsewhere"))
    status, _ = fill_in(text, monkeypatch)
    assert "Only the shops of this repository" in status and not the_form(folder).exists()
