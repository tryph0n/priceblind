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
    expect(page.locator("main input:visible:checked")).to_have_count(0)
    expect(page.locator("main").get_by_role("table")).to_have_count(0)
    expect(page.locator("main svg:visible")).to_have_count(0)


def test_with_the_keyboard_a_model_is_ticked_and_unticked_and_the_focus_stays(open_page):
    visitor = open_page()
    page = visitor.page
    opening = visitor.read_view()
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
    assert visitor.read_view() == opening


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


@pytest.mark.webkit
def test_on_a_phone_the_title_of_the_models_folds_their_list(open_page):
    visitor = open_page()
    visitor.resize(320)
    models = visitor.page.get_by_role("button", name="Models")

    visitor.pick("Model A")
    visitor.pick("Model C")
    models.click()
    expect(visitor.find_row("Model A")).to_be_visible()
    expect(visitor.find_row("Model B")).to_be_hidden()
    assert visitor.sideways_scroll() <= 0
    models.click()
    expect(visitor.find_row("Model B")).to_be_visible()
