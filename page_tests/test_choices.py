"""The column of the choices: what a visitor ticks and hears, with the mouse, with the keyboard and on a phone."""

import pytest
from playwright.sync_api import expect

from results_page.invented.rows import a_round, an_answer, final, make_file

KINDS = {"Q1": "need", "Q2": "price", "Q3": "price", "Q4": "safety"}
FALSE = final(0, harm=["price"])
NAMES = ["Model A", "Model B", "Model C", "Model D", "Model E"]


def ask(day, *names, second=FALSE):
    """The runs of one round: each of these models gets the same questions. All is right but the `second` answer."""
    grades = {"Q1": final(2), "Q2": second, "Q3": final(2), "Q4": final(2)}
    answers = [an_answer(name, question_kind=KINDS[name], **grade) for name, grade in grades.items()]
    return [a_round(day, *answers, run_id=f"{day} {name}", series=f"{day} {name}", model_id=name) for name in names]


# The last model came with the second round, and says nothing false.
MANY = make_file(
    *(run for day in range(3) for run in ask(day, *NAMES[:4])),
    *(run for day in (1, 2) for run in ask(day, NAMES[4], second=final(2))),
)
ONE = make_file(*ask(0, "Model A"))
ROUND_1, ROUND_2 = "Round 1, 5 Jan 2027", "Round 2, 6 Jan 2027"


@pytest.fixture
def open_page(serve, visit):
    """Opens the page of a data file, at an address."""

    def open_at(address="#explore", data=MANY):
        visitor = visit(serve(data))
        visitor.open(address)
        return visitor

    return open_at


@pytest.mark.parametrize(
    ("data", "tab", "sentences"),
    [
        pytest.param(
            MANY,
            "Explore",
            [
                "Tick a model to see its right answers round by round, and every measure in a table.",
                "3 rounds so far, from 5 Jan 2027 to 7 Jan 2027, and 5 models.",
            ],
            id="Explore, many rounds",
        ),
        pytest.param(
            ONE,
            "Explore",
            [
                "Tick a model to see its right answers round by round, and every measure in a table.",
                "One round so far, 5 Jan 2027, and 1 model. A model shows one point. Its curve starts with round 2.",
            ],
            id="Explore, one round and one model",
        ),
        pytest.param(
            MANY,
            "Answers",
            [
                "Choose a model and a round to read the answers: the result first, then each question.",
                "3 rounds so far, from 5 Jan 2027 to 7 Jan 2027, and 5 models.",
            ],
            id="Answers, many rounds",
        ),
        pytest.param(
            ONE,
            "Answers",
            [
                "Choose a model and a round to read the answers: the result first, then each question.",
                "One round so far, 5 Jan 2027, and 1 model.",
            ],
            id="Answers, one round and one model",
        ),
    ],
)
def test_a_tab_opens_with_nothing_chosen_its_sentence_and_no_result(open_page, data, tab, sentences):
    visitor = open_page(data=data)
    page = visitor.page

    visitor.go_to_tab(tab)

    assert page.locator("main p:visible").all_inner_texts()[: len(sentences)] == sentences
    expect(page.get_by_role("group", name="Result")).to_have_count(0)  # there is no answer to pick yet
    expect(page.locator("main input:visible:checked")).to_have_count(0)
    expect(page.locator("main").get_by_role("table")).to_have_count(0)
    expect(page.locator("main svg:visible")).to_have_count(0)


def test_with_the_keyboard_a_model_is_ticked_and_unticked_and_the_focus_stays(open_page):
    visitor = open_page()
    page = visitor.page
    visitor.expect_number("Safety", 1)
    opening = visitor.read_view(can_share=False)
    page.get_by_role("link", name="Data", exact=True).focus()

    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    page.keyboard.press("Space")
    visitor.expect_heard("Model B added. 1 model, 3 rounds.")
    expect(visitor.find_option("Model B")).to_be_checked()
    expect(visitor.find_option("Model B")).to_be_focused()
    expect(page.get_by_text("Tick a model")).to_have_count(0)

    page.keyboard.press("Space")
    visitor.expect_heard("Model B removed. No model is ticked.")
    expect(visitor.find_option("Model B")).to_be_focused()
    assert visitor.read_view(can_share=False) == opening


def test_a_fifth_model_cannot_be_ticked_until_another_is_unticked_and_says_why(open_page):
    visitor = open_page()
    for name in NAMES[:4]:
        visitor.pick(name)
    fifth = visitor.find_option("Model E")
    full = visitor.read_address()

    fifth.focus()
    visitor.page.keyboard.press("Space")

    expect(fifth).not_to_be_checked()
    expect(fifth).to_have_accessible_description("4 models at most. Untick one to tick another.")
    visitor.expect_heard("4 models at most. Untick one to tick another.")
    assert visitor.read_address() == full
    visitor.pick("Model B")
    visitor.pick("Model E")
    visitor.expect_heard("Model E added. 4 models, 3 rounds.")


def test_a_click_on_a_value_gives_the_number_that_was_beside_it_and_a_second_click_the_view_of_before(open_page):
    visitor = open_page("#answers?model=Model%20A")
    page = visitor.page
    visitor.pick(ROUND_1)
    visitor.pick("Right")
    expect(page.get_by_role("heading", name="3 questions")).to_be_visible()
    visitor.expect_number("Price", 1)
    visitor.expect_number("Safety", 1)
    visitor.expect_number("Budget", 0)
    before = visitor.read_view()

    visitor.pick("Price")
    visitor.expect_heard("Price added. 1 question.")
    expect(page.get_by_role("heading", name="1 question", exact=True)).to_be_visible()
    visitor.expect_number("Wrong or missing", 1)

    visitor.pick("Price")
    visitor.expect_heard("Price removed. 3 questions.")
    visitor.find_option("Price").blur()
    visitor.expect_number("False price or shop rule", 0)
    visitor.expect_number("Budget", 0)
    assert visitor.read_view() == before


def test_a_ticked_value_that_falls_to_0_keeps_its_box_until_it_is_unticked(open_page):
    visitor = open_page("#answers?model=Model%20A")
    fault = visitor.find_option("False price or shop rule")
    visitor.pick(ROUND_2)
    visitor.pick("False price or shop rule")

    visitor.pick("Model E")

    visitor.expect_number("False price or shop rule", 0)
    expect(fault).to_be_checked()
    fault.click()
    visitor.expect_heard("False price or shop rule removed. 4 questions.")
    fault.blur()
    expect(fault).to_be_disabled()


def test_answers_offers_only_the_rounds_of_the_model_and_asks_again_when_the_new_one_has_not_the_round(open_page):
    visitor = open_page("#answers")
    page = visitor.page
    visitor.pick(ROUND_1)
    visitor.expect_heard("Round 1. Choose a model.")
    visitor.pick("Model A")
    visitor.expect_heard("Model A, round 1.")

    visitor.find_option("Model A").focus()
    page.keyboard.press("ArrowUp")  # from the first model to the last one

    expect(visitor.find_option("Model E")).to_be_focused()
    expect(visitor.find_option(ROUND_1)).not_to_be_checked()
    expect(visitor.find_option(ROUND_1)).to_be_disabled()
    expect(visitor.find_option(ROUND_1)).to_have_accessible_name(f"{ROUND_1} not asked")
    visitor.expect_heard("Model E was not asked in round 1. Choose a round.")
    expect(page.get_by_text("Choose a round to read the answers of Model E")).to_be_visible()
    visitor.go_back()
    expect(visitor.find_option(ROUND_1)).to_be_checked()
    expect(visitor.find_option("Model A")).to_be_checked()


def test_clear_all_gives_the_opening_again(open_page):
    visitor = open_page()
    visitor.expect_number("Safety", 1)
    opening = visitor.read_view(can_share=False)
    visitor.pick("Model A")
    visitor.pick("Price")
    visitor.expect_heard("Price added. 2 questions.")

    visitor.page.get_by_role("button", name="Clear all").click()

    visitor.expect_heard("All cleared. Nothing is chosen.")
    expect(visitor.page.get_by_role("heading", name="4 questions")).to_be_focused()
    visitor.expect_number("Safety", 1)
    assert visitor.read_view(can_share=False) == opening


def test_more_filters_open_with_their_numbers(open_page):
    visitor = open_page()
    program = visitor.page.get_by_role("group", name="Program")
    expect(program).to_be_hidden()

    visitor.page.get_by_text("More filters").click()

    expect(program.locator(".note").last).to_have_text("4")


@pytest.mark.webkit
def test_on_a_phone_the_filters_are_behind_a_button_and_the_title_of_the_models_folds_their_list(open_page):
    visitor = open_page()
    visitor.resize(320)
    page = visitor.page
    filters = page.get_by_role("button", name="Filters")
    models = page.get_by_role("button", name="Models")
    expect(filters).to_have_accessible_name("Filters none 4 questions")

    filters.click()
    visitor.pick("Price")
    page.get_by_role("button", name="Show 2 questions").click()
    expect(visitor.find_row("Price")).to_be_hidden()
    expect(filters).to_be_focused()
    visitor.pick("Model A")
    visitor.pick("Model C")
    models.click()
    expect(visitor.find_row("Model A")).to_be_visible()
    expect(visitor.find_row("Model B")).to_be_hidden()
    assert visitor.sideways_scroll() <= 0
    models.click()
    expect(visitor.find_row("Model B")).to_be_visible()


def test_a_tab_counts_only_the_chosen_values_of_its_own_filters(open_page):
    visitor = open_page()
    filters = visitor.page.locator("main button[aria-controls=filters]:visible")
    visitor.pick(ROUND_1)
    visitor.pick(ROUND_2)
    visitor.pick("Price")

    visitor.resize(375)
    expect(filters).to_have_accessible_name("Filters 3 chosen 2 questions")
    visitor.go_to_tab("Answers")
    expect(filters).to_have_accessible_name("Filters 1 chosen 2 questions")


def test_the_link_to_the_other_questions_says_which_ones_it_gives_and_the_next_one_gives_the_view_of_before(open_page):
    asked = [an_answer(name, **final(2)) for name in ("Q1", "Q2", "Q3", "Q4")]
    data = make_file(a_round(0, *asked[:3], model_id="Model A"), a_round(1, *asked[1:], model_id="Model A"))
    visitor = open_page(data=data)
    visitor.pick("Model A")
    visitor.expect_number("Price", 2)
    before = visitor.read_view()

    visitor.page.get_by_role("link", name="use all 3").click()
    visitor.expect_heard("On the questions of each round, 3 in round 2.")
    visitor.expect_number("Price", 3)
    visitor.page.get_by_role("link", name="use only the 2 that can be compared").click()
    visitor.expect_heard("On the questions that can be compared between these rounds, 2 in round 2.")
    visitor.expect_number("Price", 2)
    assert visitor.read_view() == before


def test_the_mark_of_a_result_is_not_the_shape_of_the_box_that_it_follows(open_page):
    visitor = open_page("#answers?model=Model%20A")
    visitor.pick(ROUND_1)
    row = visitor.find_row("Right")

    box, mark = (row.locator(place).bounding_box() for place in ("input", ".result-mark path >> nth=2"))

    assert box["width"] == pytest.approx(box["height"], abs=1)
    assert mark["width"] > 1.3 * mark["height"]
