"""The way out of the page noter.html: the text of the grades, copied or in a file.

tests/test_page_copied_text.py proves the text itself.
"""

import re

import pytest
from playwright.sync_api import expect

from page_tests.grader import Grader
from page_tests.test_grading import NO_STORAGE, grade_right
from results_page.invented.answers import tell_answers

SET, RULE = tell_answers()["set"], tell_answers()["rule"]
HEAD = ["Notes priceblind, format 1", f"lot={SET} règle={RULE} notées=1 total=9"]
CODES = [answer["code"] for answer in tell_answers()["answers"]]
COPIED = "Copié\u00a0: 1 note. Collez le texte dans la conversation où l’on vous a demandé de noter."
REFUSED = "navigator.clipboard.writeText = () => Promise.reject(new DOMException('no', 'NotAllowedError'));"


@pytest.fixture
def grader(site, visit, context):
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    return visit(site, Grader)


def read_clipboard(page):
    return page.evaluate("navigator.clipboard.readText()").split("\n")


@pytest.mark.parametrize("width", [390, 1280])
def test_the_keyboard_alone_grades_an_answer_and_copies_the_text(grader, page, width):
    grader.resize(width)
    grader.open("#2")
    grader.type_keys("c", "a")
    if width == 390:
        grader.tab_until(page.locator("#where"), key="Shift+Tab")
        grader.type_keys("Enter")
    way = "Tab" if width == 390 else "Shift+Tab"
    grader.tab_until(page.get_by_role("button", name="Copier mes notes", exact=True), key=way)
    grader.type_keys("Enter")

    expect(page.get_by_text(COPIED)).to_be_visible()
    assert read_clipboard(page) == [
        *HEAD,
        f"2 {CODES[1]} complète erreurs=aucune",
        "à_finir",
        "à_noter 1,3-9",
        "fin 1",
        "",
    ]


def test_the_page_says_if_a_grade_changed_since_the_last_copy(grader, page):
    grader.open("#1")
    expect(page.get_by_text("Rien à copier pour l’instant.")).to_be_visible()
    expect(page.get_by_role("button", name="Copier mes notes", exact=True)).to_be_disabled()
    grade_right(grader)
    expect(page.get_by_text("Pas encore copiées\u00a0: 1 sur 9.")).to_be_visible()
    grader.press("Copier mes notes")
    expect(page.get_by_text(COPIED)).to_be_visible()

    grader.press("Corriger la 1")
    grader.press("Partielle")
    expect(page.get_by_text("Des notes ont changé depuis la dernière copie.")).to_be_visible()
    grader.press("Complète")
    page.reload()

    expect(page.get_by_text("Déjà copiées. Vous pouvez recommencer.")).to_be_visible()


def test_the_place_of_the_copy_names_the_answers_that_are_begun_and_not_finished(grader, page):
    grader.open("#1")
    grade_right(grader)
    grader.press("Partielle")
    not_in_it = "Finissez la réponse 2\u00a0: commencée mais pas finie, elle n’est pas dans la copie."
    expect(page.get_by_text(re.compile("^Pas encore copiées\u00a0: 1 sur 9\\.$"))).to_be_visible()  # they are on it

    grader.press("Copier mes notes")
    expect(page.get_by_text(f"{COPIED} {not_in_it}", exact=True)).to_be_visible()

    grader.press("Réponse suivante")
    grader.press("Ratée")
    grader.press("Réponse suivante")
    expect(page.get_by_text("Finissez les réponses 2 et 3\u00a0: commencées mais pas finies")).to_be_visible()

    for name in ("Réponse précédente", "Réponse précédente", "Aucune erreur", "Aucune erreur"):
        grader.press(name)
    expect(page.get_by_text("Des notes ont changé depuis la dernière copie.", exact=True)).to_be_visible()


def test_a_browser_that_refuses_the_copy_shows_the_text_selected_and_gives_a_file(grader, page, tmp_path):
    page.add_init_script(REFUSED)
    grader.open("#1")
    grade_right(grader)

    grader.press("Copier mes notes")

    text = page.get_by_label("Texte de vos notes")
    expect(text).to_be_focused()
    page.keyboard.press("ControlOrMeta+c")  # all of it is selected
    expect(page.get_by_text(COPIED)).to_be_visible()
    assert read_clipboard(page) == text.input_value().split("\n")
    assert read_clipboard(page)[:3] == [*HEAD, f"1 {CODES[0]} complète erreurs=aucune"]

    with page.expect_download() as found:
        grader.press("Enregistrer un fichier")
    found.value.save_as(tmp_path / "notes.txt")
    assert found.value.suggested_filename == f"notes-priceblind-{SET}.txt"
    assert (tmp_path / "notes.txt").read_text(encoding="utf-8").split("\n") == read_clipboard(page)
    expect(page.get_by_text(re.compile("^Fichier enregistré\u00a0: 1 note\\."))).to_be_visible()


def test_the_grades_of_a_former_set_are_copied_and_none_shows_on_the_new_one(grader, page):
    grader.open("#1")
    grade_right(grader)
    grader.expect_left("8 à noter")
    grader.change_set("0badcafe")

    page.reload()  # at the answer 2
    grader.press("Réponse précédente")
    assert grader.read_grade() == {"on": [], "touched": []}
    grader.expect_left("9 à noter")
    grader.press("Copier les notes d’avant")  # it stays in reach on the next answers

    expect(page.get_by_text(COPIED)).to_be_visible()
    assert read_clipboard(page) == [
        *HEAD,
        f"1 {CODES[0]} complète erreurs=aucune",
        "à_finir",
        "à_noter 2-9",
        "fin 1",
        "",
    ]

    told = page.get_by_text("De nouvelles réponses sont arrivées.")
    page.reload()
    expect(page.get_by_role("button", name="Copier les notes d’avant")).to_be_visible()
    expect(told).to_have_count(0)


def test_a_former_grade_that_is_damaged_is_counted_beside_the_copy_of_the_others(grader, page):
    grader.open("#1")
    grade_right(grader)
    grade_right(grader)
    grader.expect_left("7 à noter")
    page.evaluate("key => localStorage.setItem(key, '{')", f"priceblind.notes.{SET}.2")
    grader.change_set("0badcafe")

    page.reload()

    expect(page.get_by_text(re.compile("De nouvelles réponses sont arrivées.*Une autre est illisible"))).to_be_visible()
    grader.press("Copier les notes d’avant")
    expect(page.get_by_text(COPIED)).to_be_visible()


@pytest.mark.parametrize(
    "damaged",
    [pytest.param("", id="the entry of the set"), pytest.param(".1", id="its only grade")],
)
def test_a_former_set_that_cannot_be_copied_is_said(grader, page, damaged):
    grader.open("#1")
    grade_right(grader)
    grader.expect_left("8 à noter")
    page.evaluate("key => localStorage.setItem(key, '{')", f"priceblind.notes.{SET}{damaged}")
    grader.change_set("0badcafe")

    page.reload()

    expect(page.get_by_text("Votre note sur une réponse d’avant est illisible")).to_be_visible()
    expect(page.get_by_role("button", name="Copier les notes d’avant")).to_have_count(0)


def test_a_page_that_saves_nothing_still_asks_for_a_begun_grade_after_the_copy(grader, page):
    page.add_init_script(NO_STORAGE)
    grader.open("#1")
    grade_right(grader)
    grader.press("Partielle")
    grader.press("Copier mes notes")
    expect(page.get_by_text(COPIED)).to_be_visible()

    with page.expect_event("dialog") as asked:
        page.close(run_before_unload=True)

    assert asked.value.type == "beforeunload"
    asked.value.dismiss()


def test_a_page_that_saves_nothing_closes_without_a_word_once_its_grades_are_copied(grader, page):
    page.add_init_script(NO_STORAGE)
    grader.resize(390)
    grader.open("#1")
    grade_right(grader)
    grader.press("Copier mes notes maintenant")
    expect(page.get_by_text(COPIED)).to_be_visible()

    grader.press("Fermer")
    grade_right(grader)
    with page.expect_event("dialog") as asked:
        page.close(run_before_unload=True)
    asked.value.dismiss()
    grader.press("Copier mes notes maintenant")
    expect(page.get_by_text(re.compile("^Copié\u00a0: 2 notes"))).to_be_visible()

    questions = []
    page.on("dialog", lambda dialog: (questions.append(dialog.type), dialog.accept()))
    page.reload()
    assert questions == []
