"""The page to grade, noter.html: how a person reads the answers, one at a time, and what the page says without them."""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from page_tests.grader import Grader
from results_page import check_site, make_site
from results_page.invented.answers import tell_answers

FIRST, SECOND, THIRD = (answer["messages"][0] for answer in tell_answers()["answers"][:3])


def test_the_arrows_go_from_an_answer_to_the_next_with_the_focus_on_its_question_and_back_undoes_them(site, visit):
    grader = visit(site, Grader)
    grader.open("#2")

    grader.press("Réponse suivante")
    grader.expect_at(3, THIRD)
    grader.go_back()
    grader.expect_at(2, SECOND)
    grader.press("Réponse précédente")
    grader.expect_at(1, FIRST)


def test_an_address_out_of_the_list_opens_the_first_answer_to_grade_and_says_so(site, visit):
    grader = visit(site, Grader)

    grader.open("#10")

    expect(grader.page.get_by_text("Ce numéro n’est pas dans la liste.")).to_be_visible()
    assert grader.read_address() == "#1"


def test_the_page_to_grade_never_asks_for_the_results(site, visit, page):
    asked = []
    page.on("request", lambda request: asked.append(urlsplit(request.url).path))
    grader = visit(site, Grader)

    grader.open()
    page.wait_for_load_state("networkidle")

    assert [path for path in asked if ".json" in path] == [f"/{check_site.TO_GRADE}"]


def test_a_site_with_no_answers_says_that_there_is_nothing_to_grade(serve, page):
    page.goto(f"{serve(make_site.invented_data())}noter.html")

    expect(page.get_by_role("heading", level=1)).to_have_text("Rien à noter")


def test_a_file_that_is_cut_is_said_and_can_be_asked_for_again(site, visit, page):
    page.route(f"**/{check_site.TO_GRADE}", lambda route: route.fulfill(body=route.fetch().text()[:-8]), times=1)
    grader = visit(site, Grader)
    grader.open()
    assert "Le fichier des réponses est abîmé" in grader.read_problem()

    grader.press("Essayer encore")

    expect(page.get_by_role("heading", name="Ce que le client a lu")).to_be_visible()


@pytest.mark.parametrize("width", [320, 390, 768, 1280])
def test_no_answer_scrolls_to_the_side(site, visit, width):
    grader = visit(site, Grader)
    grader.resize(width)
    grader.open()

    def measure(number):
        grader.open(f"#{number}")
        return grader.sideways_scroll()

    assert {number: measure(number) for number in range(1, 10)} == dict.fromkeys(range(1, 10), 0)


def test_the_expected_answer_stays_at_hand_on_a_phone_while_a_long_answer_is_read(site, visit, page):
    grader = visit(site, Grader)
    grader.resize(390)
    grader.open("#6")
    line = page.get_by_role("button", name="Attendu : ")
    expect(line).to_be_hidden()

    page.get_by_text("Pinceau").last.scroll_into_view_if_needed()

    expect(line).to_be_visible()
    before = line.bounding_box()["height"]
    line.click()
    assert line.bounding_box()["height"] > before
