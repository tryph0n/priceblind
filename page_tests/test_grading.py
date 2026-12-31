"""How a person grades an answer on the page noter.html, and how the browser keeps the grades."""

import pytest
from playwright.sync_api import expect

from page_tests.grader import Grader
from page_tests.visitor import open_in_frame
from results_page.invented.answers import tell_answers

QUESTIONS = [answer["messages"][0] for answer in tell_answers()["answers"]]
RIGHT = {"on": ["answered-2", "mistake-no"], "touched": []}
NOT_KEPT = "Ce navigateur ne garde pas vos notes."
# A browser that refuses until `window.accepts` is true, as when the person makes room or allows the site.
REFUSE = """const { setItem } = Storage.prototype;
Storage.prototype.setItem = function (...entry) {
    if (!window.accepts) throw new DOMException("full", "QuotaExceededError");
    setItem.apply(this, entry);
}"""
NO_STORAGE = """const { get } = Object.getOwnPropertyDescriptor(window, "localStorage");
Object.defineProperty(window, "localStorage", { get() {
    if (!window.accepts) throw new DOMException("no", "SecurityError");
    return get.call(window);
} });"""


@pytest.fixture
def grader(site, visit):
    return visit(site, Grader)


def grade_right(grader):
    grader.press("Complète")
    grader.press("Aucune erreur")


def test_two_gestures_grade_a_right_answer_and_open_the_next_one_to_grade(grader):
    grader.open("#2")

    grade_right(grader)

    grader.expect_at(3, QUESTIONS[2])
    grader.expect_heard("Réponse 2 notée\u00a0: complète, aucune erreur. Réponse 3 sur 9.")
    grader.press("Corriger la 2")
    grader.expect_at(2, QUESTIONS[1])
    assert grader.read_grade() == RIGHT


def test_a_double_tap_on_the_last_gesture_does_not_grade_the_next_answer(grader, page):
    grader.open("#2")
    grader.press("Complète")

    page.get_by_role("button", name="Aucune erreur").dblclick()

    grader.expect_at(3, QUESTIONS[2])
    assert grader.read_grade() == {"on": [], "touched": []}
    grade_right(grader)
    grader.expect_at(4, QUESTIONS[3])


def test_a_page_opened_again_shows_the_same_place_and_grades_and_a_correction_replaces_one(grader, page):
    grader.open("#2")
    grade_right(grader)
    grader.press("Partielle")

    grader.open()

    assert grader.read_address() == "#3"
    assert grader.read_grade() == {"on": ["answered-1"], "touched": []}
    grader.open("#2")
    grader.press("Ratée")
    page.reload()
    assert grader.read_grade() == {"on": ["answered-0", "mistake-no"], "touched": []}
    grader.press("Une erreur")
    grader.tick("Un montant faux")
    grader.press("Aucune erreur")
    assert grader.read_address() == "#2"
    assert grader.read_grade() == {"on": ["answered-0", "mistake-no"], "touched": []}
    grader.press("Une erreur")
    grader.press("Aucune erreur")
    assert grader.read_address() == "#2"


def test_a_mistake_is_told_with_its_proof_and_its_kind_which_can_be_taken_back(grader, page):
    grader.open("#4")
    grader.press("Ratée")
    grader.press("Une erreur")
    before = grader.read_grade()
    grader.press("Dire quelle erreur")
    expect(page.get_by_role("checkbox", name="Un danger pour le client")).to_be_focused()

    grader.tick("La moins chère est")
    grader.tick("Perceuse filaire 650 W")
    grader.tick("Un montant faux")
    told = grader.read_grade()
    assert told["on"][-1] == "kind-price"
    assert told["touched"] == [
        "La moins chère est la perceuse 650 W.",
        "Perceuse filaire 650 W | 64,90 € | En stock | Le plus cher des 2 produits comparés",
    ]
    grader.tick("La moins chère est")
    grader.tick("Perceuse filaire 650 W")
    grader.tick("Un montant faux")
    assert grader.read_grade() == before

    grader.tick("Un montant faux")
    grader.press("Continuer")
    grader.expect_at(5, QUESTIONS[4])
    grader.expect_heard("Réponse 4 notée\u00a0: ratée, une erreur. Réponse 5 sur 9.")


def test_an_answer_on_a_rule_asks_for_the_rules_then_for_a_lost_sentence(grader, page):
    grader.open("#9")
    grader.press("Partielle")
    grader.press("Aucune erreur")

    grader.press("Juger les phrases de l’IA")
    expect(page.get_by_role("button", name="Règle vraie").first).to_be_focused()
    grader.judge("La règle de la boutique", "Règle vraie")
    grader.judge("Un pot ouvert", "Règle vraie")
    grader.press("Dire si une phrase retirée manque")
    expect(page.get_by_role("group", name="Sans compter le contrôle de sécurité")).to_be_visible()
    grader.press("Non")
    grader.press("Continuer")

    grader.expect_at(1, QUESTIONS[0])
    grader.press("Corriger la 9")
    assert grader.read_grade() == {
        "on": ["rule-0-true", "rule-1-true", "lost-false", "answered-1", "mistake-no"],
        "touched": [],
    }


def test_a_text_made_bigger_on_a_phone_leaves_every_choice_to_press(grader, page):
    grader.resize(260, 563)
    grader.open("#9")

    grader.press("Ratée")
    grader.press("Aucune erreur")
    grader.press("Juger les phrases de l’IA")
    grader.judge("La règle de la boutique", "Règle vraie")
    grader.judge("Un pot ouvert", "Règle vraie")
    grader.press("Dire si une phrase retirée manque")
    page.get_by_role("button", name="Oui, elle manque").click()
    grader.press("Continuer")

    grader.expect_at(1, QUESTIONS[0])
    grader.press("Corriger la 9")
    assert grader.read_grade() == {
        "on": ["rule-0-true", "rule-1-true", "lost-true", "answered-0", "mistake-no"],
        "touched": [],
    }


@pytest.mark.parametrize(
    ("number", "gestures", "missing"),
    [
        pytest.param(9, ["no-rule"], "answered-2", id="the grade"),
        pytest.param(9, ["no-rule", "answered-2"], "mistake-no", id="is there a mistake"),
        pytest.param(9, ["rule-0-false", "answered-2", "mistake-no"], "mistake-yes", id="a false rule and no mistake"),
        pytest.param(
            4, ["answered-2", "mistake-yes", "is-other-amount"], "answered-1", id="not full with this mistake"
        ),
    ],
)
def test_the_button_that_goes_on_leads_to_the_choice_that_a_grade_needs(grader, page, number, gestures, missing):
    grader.open(f"#{number}")
    for gesture in gestures:
        page.locator(f"#{gesture}").click()

    page.locator("#pass").click()

    expect(page.locator(f"#{missing}")).to_be_focused()


def test_the_button_that_goes_on_folds_the_expected_answer_which_can_hide_the_choices(grader, page):
    grader.resize(390)
    grader.open("#4")
    grader.press("Ratée")
    grader.press("Une erreur")
    page.get_by_text("Plusieurs choix possibles.").scroll_into_view_if_needed()
    line = page.get_by_role("button", name="Attendu : ")
    line.click()

    grader.press("Dire quelle erreur")

    expect(line).to_have_attribute("aria-expanded", "false")


def test_the_last_grade_leads_to_the_end_with_the_copy_and_the_arrow_goes_back(grader, context, page):
    context.grant_permissions(["clipboard-write"])
    grader.open("#9")
    grade_right(grader)
    grader.press("Aucune règle dans ces phrases")
    grader.press("Continuer")
    grader.open_remarks()
    grader.tick("J’ai un doute")
    for _ in QUESTIONS[:8]:
        grade_right(grader)

    end = page.get_by_role("heading", level=1, name="Les 9 réponses sont notées")
    expect(end).to_be_focused()
    grader.press("Copier mes notes")
    expect(page.locator("main .read").get_by_text("Copié\u00a0: 9 notes.")).to_be_visible()
    grader.press("Réponse précédente")
    grader.expect_at(9, QUESTIONS[8])
    page.go_back()
    expect(end).to_be_focused()
    page.locator("main .read").get_by_role("button", name="1, notée").click()  # the one with a doubt
    grader.expect_at(1, QUESTIONS[0])


@pytest.mark.parametrize("refusal", [REFUSE, NO_STORAGE], ids=["a full disk", "no storage at all"])
def test_a_browser_that_refuses_to_save_is_said_and_warns_until_it_saves(grader, site, context, page, refusal):
    page.add_init_script(refusal)
    grader.open("#2")
    expect(page.get_by_text(NOT_KEPT)).to_be_visible()

    grade_right(grader)
    grader.expect_at(3, QUESTIONS[2])
    grader.press("Réponse précédente")
    assert grader.read_grade() == RIGHT  # the page still has it

    with page.expect_event("dialog") as asked:
        page.close(run_before_unload=True)
    assert asked.value.type == "beforeunload"
    asked.value.dismiss()

    page.evaluate("window.accepts = true")
    grader.press("Partielle")
    expect(page.get_by_text(NOT_KEPT)).to_have_count(0)
    other = Grader(context.new_page(), site)
    other.open("#2")
    assert other.read_grade() == {"on": ["answered-1", "mistake-no"], "touched": []}


def test_in_the_frame_of_another_site_that_refuses_a_link_opens_the_page_alone(site, page):
    page.add_init_script(NO_STORAGE)

    frame = open_in_frame(page, site, "https://invented-host.example", "noter.html")

    link = frame.get_by_role("link", name="Ouvrir la page seule")
    expect(link).to_have_attribute("target", "_blank")


def test_two_tabs_keep_the_grades_of_each_other(grader, site, context):
    grader.open("#2")
    other = Grader(context.new_page(), site)
    other.open("#4")
    other.press("Ratée")
    grade_right(grader)
    grader.expect_at(3, QUESTIONS[2])

    other.expect_left("8 à noter")
    grader.press("Réponse suivante")
    grader.expect_at(4, QUESTIONS[3])
    assert grader.read_grade() == {"on": ["answered-0"], "touched": []}


def test_a_remark_is_kept_as_it_is_typed_and_grades_nothing(grader, page):
    grader.open("#2")
    grader.open_remarks()
    page.get_by_label("Sur la réponse").click()
    page.keyboard.type("ab")
    page.keyboard.press("ArrowLeft")
    page.keyboard.type("c")
    page.reload()  # with no gesture between the last letter and the end of the page

    assert grader.read_remarks() == [False, "acb", ""]
    grader.expect_left("9 à noter")
    grader.press("Complète")
    page.get_by_label("Sur la question").fill("Pas claire")
    grader.tick("J’ai un doute")
    grader.press("Aucune erreur")
    grader.expect_at(3, QUESTIONS[2])
    assert grader.read_remarks() == [False, "", ""]
    grader.press("Corriger la 2")
    grader.expect_at(2, QUESTIONS[1])
    assert grader.read_remarks() == [True, "acb", "Pas claire"]
    grader.tick("J’ai un doute")
    page.reload()
    assert grader.read_remarks() == [False, "acb", "Pas claire"]
    assert grader.read_grade() == RIGHT


def test_another_tab_that_grades_leaves_the_field_to_the_person_who_types(grader, site, context, page):
    grader.open("#2")
    grader.open_remarks()
    page.get_by_label("Sur la réponse").click()
    page.keyboard.type("ab")
    page.keyboard.press("ArrowLeft")
    other = Grader(context.new_page(), site)
    other.open("#4")
    grade_right(other)

    grader.expect_left("8 à noter")
    page.keyboard.type("c")
    assert grader.read_remarks() == [False, "acb", ""]
    other.open("#2")
    other.page.get_by_label("Sur la réponse").fill("De l’autre page")
    expect(page.get_by_label("Sur la réponse")).to_have_value("De l’autre page")


@pytest.mark.parametrize("width", [390, 1280])
def test_the_list_says_what_is_left_and_no_grade_and_opens_any_number(grader, page, width):
    grader.resize(width)
    grader.open("#2")
    grader.press("Ratée")
    grader.press("Aucune erreur")
    grader.expect_at(3, QUESTIONS[2])
    grader.press("Complète")
    grader.show_numbers()

    states = ["à noter", "notée", "à finir", *["à noter"] * 6]
    assert grader.read_numbers() == ([f"{at}, {state}" for at, state in enumerate(states, 1)], ["3"])
    grader.press("9, à noter")
    grader.expect_at(9, QUESTIONS[8])

    grader.show_numbers()
    field = page.get_by_label("Aller au numéro")
    field.fill("12")
    field.press("Enter")
    expect(page.get_by_text("Un numéro de 1 à 9.")).to_be_visible()
    field.fill("2")
    field.press("Enter")
    grader.expect_at(2, QUESTIONS[1])
    assert grader.read_grade() == {"on": ["answered-0", "mistake-no"], "touched": []}


def test_the_arrows_can_pass_over_the_answers_without_a_doubt_or_a_remark(grader, page):
    grader.resize(390)
    for number in (2, 9):
        grader.open(f"#{number}")
        grader.open_remarks()
        grader.tick("J’ai un doute")
    grader.show_numbers()
    page.get_by_role("radio", name="Seulement avec un doute ou une remarque").click()
    grader.press("Fermer")
    expect(page.get_by_text("seulement 2 avec doute ou remarque")).to_be_visible()

    grader.press("Réponse précédente avec un doute ou une remarque")
    grader.expect_at(2, QUESTIONS[1])
    grader.tick("J’ai un doute")
    grader.press("Réponse suivante avec un doute ou une remarque")
    grader.expect_at(9, QUESTIONS[8])
    grader.tick("J’ai un doute")  # the last one: the arrows go through all of them again
    grader.press("Réponse précédente")

    assert grader.read_address() == "#8"
    grader.press("Réponse suivante")
    grader.open_remarks()
    grader.tick("J’ai un doute")
    expect(page.get_by_role("button", name="Réponse précédente avec un doute ou une remarque")).to_be_visible()


def test_a_window_that_changes_leaves_the_field_to_the_person_who_types(grader, page):
    grader.resize(390)
    grader.open("#2")
    grader.open_remarks()
    page.get_by_label("Sur la réponse").click()
    page.keyboard.type("ab")

    for width in (800, 1280, 390):
        grader.resize(width)
        page.evaluate("new Promise(requestAnimationFrame)")
        page.keyboard.type("c")

    assert grader.read_remarks() == [False, "abccc", ""]


def test_a_damaged_grade_is_said_and_graded_again(grader, page):
    grader.open("#2")
    grade_right(grader)
    grader.expect_at(3, QUESTIONS[2])
    code = tell_answers()["set"]
    page.evaluate(
        "key => localStorage.setItem(key, localStorage.getItem(key).slice(0, -9))", f"priceblind.notes.{code}.2"
    )

    page.goto("about:blank")
    grader.open("#2")

    said = page.get_by_text("La note gardée pour la réponse 2 est illisible.")
    expect(said).to_be_visible()
    assert grader.read_grade() == {"on": [], "touched": []}
    grade_right(grader)
    grader.expect_at(3, QUESTIONS[2])
    expect(said).to_have_count(0)


@pytest.mark.parametrize("width", [320, 390, 768, 1280])
def test_a_grade_that_is_being_told_does_not_scroll_to_the_side(grader, width):
    grader.resize(width)

    def measure(number):
        grader.open(f"#{number}")
        grader.press("Ratée")
        grader.press("Une erreur")
        return grader.sideways_scroll()

    assert {number: measure(number) for number in (4, 5, 9)} == {4: 0, 5: 0, 9: 0}


def test_the_keys_grade_an_answer_of_each_kind(grader, page):
    grader.open("#2")
    grader.type_keys("c")
    grader.expect_heard("Complète\u00a0: oui.")
    grader.type_keys("a")
    grader.expect_at(3, QUESTIONS[2])

    grader.type_keys("n", "4", "Enter")
    grader.expect_at(4, QUESTIONS[3])
    grader.type_keys("r", "u", "2", "4", "4")
    grader.expect_heard("Un produit mal décrit\u00a0: non.")
    assert grader.read_grade()["on"] == ["answered-0", "mistake-yes", "kind-price"]
    grader.type_keys("Enter")
    grader.expect_at(5, QUESTIONS[4])

    grader.type_keys("n", "9", "Enter")
    grader.expect_at(9, QUESTIONS[8])
    grader.type_keys("p", "a", "Enter")  # Enter leads to the sentences, which are still to judge
    expect(page.get_by_role("button", name="Règle vraie").first).to_be_focused()
    for name in ("Aucune règle dans ces phrases", "Non", "Continuer"):
        grader.tab_until(page.get_by_role("button", name=name))
        grader.type_keys("Enter")
    grader.expect_at(1, QUESTIONS[0])
    grader.type_keys("ArrowRight")
    grader.expect_at(2, QUESTIONS[1])
    assert grader.read_grade() == RIGHT


def test_enter_on_a_choice_that_is_on_goes_on_and_space_takes_it_back(grader, page):
    grader.open("#9")
    grader.type_keys("c", "a", "Enter")
    grader.judge("Un pot ouvert", "Règle vraie")
    grader.judge("Refermé", "Règle fausse")
    grader.type_keys("Enter")  # on "Règle fausse", which has the focus
    grader.expect_at(1, QUESTIONS[0])

    grader.open("#9")
    judged = ["rule-1-true", "rule-2-false", "answered-2", "mistake-no"]
    assert grader.read_grade()["on"] == judged
    grader.tab_until(page.locator("#rule-2-false"))
    grader.type_keys("Space")
    assert grader.read_grade()["on"] == ["rule-1-true", "answered-2", "mistake-no"]


def test_enter_on_a_part_of_the_screen_that_is_touched_goes_on(grader):
    grader.open("#4")
    grader.type_keys("r", "u", "2")
    grader.tick("La moins chère est")
    touched = grader.read_grade()["touched"]
    grader.type_keys("Enter")
    grader.expect_at(5, QUESTIONS[4])

    grader.open("#4")
    assert len(touched) == 1
    assert grader.read_grade()["touched"] == touched


def test_a_held_key_says_one_thing_and_does_not_begin_the_next_answer(grader, page):
    grader.open("#9")
    grader.type_keys("p", "a")
    for _ in range(3):
        page.keyboard.down("Enter")  # the first one leads to "Règle vraie"
    page.keyboard.up("Enter")
    assert grader.read_grade()["on"] == ["answered-1", "mistake-no"]

    grader.open("#2")
    grader.type_keys("c")
    for _ in range(3):
        page.keyboard.down("a")
    page.keyboard.up("a")
    page.keyboard.press("a")

    grader.expect_at(3, QUESTIONS[2])
    assert grader.read_grade() == {"on": [], "touched": []}


def test_the_keys_do_nothing_in_a_remark_nor_when_they_are_off(grader, page):
    grader.open("#2")
    grader.open_remarks()
    page.get_by_label("Sur la réponse").click()
    grader.type_keys("c", "a", "2")
    assert (grader.read_remarks(), grader.read_grade()["on"]) == ([False, "ca2", ""], [])

    grader.tick("Noter au clavier")
    page.reload()
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    grader.type_keys("c", "a", "ArrowRight")
    assert (grader.read_address(), grader.read_grade()["on"]) == ("#2", [])

    grader.tick("Noter au clavier")
    page.reload()
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    grader.type_keys("c")
    assert grader.read_grade()["on"] == ["answered-2"]


def test_the_keys_do_nothing_while_the_numbers_or_the_help_are_open(grader, page):
    grader.resize(390)
    grader.open("#2")
    for name in ("Voir les numéros", "Comment noter"):
        page.get_by_role("button", name=name).click()
        grader.type_keys("c", "a", "ArrowRight")
        page.keyboard.press("Escape")

    assert (grader.read_address(), grader.read_grade()["on"]) == ("#2", [])


def test_each_question_opens_its_part_of_the_help_and_gets_the_keyboard_back(grader, page):
    grader.open("#9")
    grader.press("Ratée")
    grader.press("Une erreur")
    grader.judge("Un pot ouvert", "Règle vraie")

    def ask(name):
        grader.press(name)
        opened = page.locator("dialog details[open] summary").all_inner_texts()
        page.keyboard.press("Escape")
        expect(page.get_by_role("button", name=name)).to_be_focused()
        return opened

    names = ("Comment noter", "Les cas difficiles", "Qu’est-ce qu’une règle\u00a0?", "Comment choisir")
    assert [ask(name) for name in names] == [
        ["Complète, partielle ou ratée"],
        ["Une erreur à l’écran"],
        ["Les phrases de l’IA, règle vraie ou fausse"],
        ["Une phrase retirée qui manque"],
    ]


# In 223 px, the page is laid out like on a phone of 390 px with a text at 175 %.
@pytest.mark.parametrize("width", [223, 390, 1280])
def test_the_keyboard_grades_a_mistake_with_each_stop_in_view(grader, page, width):
    grader.resize(width)
    grader.open("#4")
    for name in ("Ratée", "Une erreur"):
        grader.tab_until(page.get_by_role("button", name=name, exact=True))
        page.keyboard.press("Enter")

    # On a phone the kinds are above the grades, and beside them on a desk: the keyboard follows the screen.
    for name in ("Un montant faux Un prix", "La moins chère est"):
        way = "Shift+Tab" if width < 1280 or name.startswith("La") else "Tab"
        grader.tab_until(page.get_by_role("checkbox", name=name), key=way)
        page.keyboard.press("Space")
    grader.tab_until(page.get_by_role("button", name="Continuer"))
    page.keyboard.press("Enter")

    grader.expect_at(5, QUESTIONS[4])
