"""Journeys 8, 10 and 11 on a phone and with the keyboard alone. The width of each tab alone is in test_widths.py."""

import re

import pytest
from playwright.sync_api import expect

from results_page.invented.rows import a_round, an_answer, final, make_file

SMALL, LARGE = "INVENTED/small", "INVENTED/large"
HTML = "<img src=x onerror=alert(1)>"
FAULT = final(0, harm=["price"])
CHART = re.compile("Right answers over the rounds, one line for each model")


def ask(day, model, right, question=None):
    """The run of one model in one round: `right` of 8 answers are right, the others hold a false price."""
    answers = [
        an_answer(f"Q{index}", **({"question": question} if question else {}), **(final(2) if index < right else FAULT))
        for index in range(8)
    ]
    return a_round(day, *answers, run_id=f"{day} {model}", series=f"{day} {model}", model_id=model)


DATA = make_file(*(ask(day, model, right + 2 * day) for day in range(3) for model, right in ((SMALL, 2), (LARGE, 3))))
HOSTILE = make_file(ask(0, SMALL, 0, question=HTML))


@pytest.fixture
def open_page(serve, visit):
    """Opens the page of a data file, at an address, with a width."""

    def open_at(address="#explore", data=DATA, width=1280):
        visitor = visit(serve(data))
        visitor.resize(width)
        visitor.open(address)
        return visitor

    return open_at


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_a_visitor_ticks_a_model_reads_its_answers_opens_one_and_the_page_never_scrolls_to_the_side(open_page, width):
    visitor = open_page(width=width)
    page = visitor.page
    filters = page.get_by_role("button", name="Filters")
    if width < 768:
        filters.click()
        assert visitor.sideways_scroll() <= 0
        page.get_by_role("button", name=re.compile("^Show ")).click()
        expect(filters).to_be_focused()
    visitor.pick(SMALL)
    expect(page.get_by_role("img", name=CHART)).to_be_visible()
    assert visitor.sideways_scroll() <= 0

    visitor.go_to_tab("Answers")
    visitor.pick(SMALL)
    visitor.pick("Round 3, 7 Jan 2027")
    visitor.find_answers().first.get_by_role("link").click()

    expect(page.locator("#open-answer")).to_be_visible()
    assert visitor.sideways_scroll() <= 0


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 768])
def test_a_link_with_an_unknown_model_gives_its_sentence_inside_the_window(open_page, width):
    visitor = open_page(f"#explore?models={HTML}", width=width)

    sentence = visitor.page.get_by_role("alert")

    expect(sentence).to_have_text("This link names a model that is not in the data.")
    expect(sentence).to_be_in_viewport()
    assert visitor.sideways_scroll() <= 0


def test_with_the_keyboard_alone_two_models_are_ticked_and_a_count_of_faults_opens_its_answers(open_page):
    visitor = open_page()
    page = visitor.page

    for model in (LARGE, SMALL):
        visitor.tab_until(visitor.find_option(model))
        page.keyboard.press("Space")
    expect(page.get_by_role("img", name=CHART)).to_be_visible()
    visitor.tab_until(page.get_by_role("link", name=re.compile(r"^\d+ of 8: False price or shop rule")).first)
    page.keyboard.press("Enter")

    expect(visitor.find_answers().first).to_be_visible()


def test_with_the_keyboard_alone_an_answer_with_html_opens_as_text_and_escape_gives_the_focus_back(open_page):
    visitor = open_page(f"#answers?model={SMALL}", HOSTILE)
    page = visitor.page
    link = visitor.find_answers().get_by_role("link").first

    visitor.tab_until(link)
    page.keyboard.press("Enter")
    panel = page.locator("#open-answer")
    expect(panel.get_by_role("heading", level=2)).to_have_text(HTML)
    expect(page.locator("main img")).to_have_count(0)
    page.keyboard.press("Escape")

    expect(panel).to_have_count(0)
    expect(link).to_be_focused()
