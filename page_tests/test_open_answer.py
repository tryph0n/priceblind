"""One open answer in a browser: how it opens and closes, what it holds, and its links."""

import re
from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from page_tests.visitor import FRAMED, Visitor, open_in_frame
from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file, provisional

RIGHT, WRONG = final(2), final(0)
MANY = make_file(a_round(0, *[an_answer(f"Q{number}", **(RIGHT if number else WRONG)) for number in range(31)]))
MARKUP = "<img src=x onerror=alert(1)>"
FRENCH = {
    "question": "Vous avez une perceuse ?\nPour du béton.",
    "question_key": "La perceuse filaire.",
    "screen": "[customer] Vous avez une perceuse ?\nOui.\n  [card] Perceuse filaire | 64,83 € | En stock | \n"
    "  [total] 2 × Perceuse filaire = 129,66 €\n\n[customer] Pour du béton.\nCelle-ci.",
    "removed_sentences": ["La Perceuse filaire [P1] coûte 60 €.", "Un autre outil [P2]."],
}


@pytest.fixture
def open_list(serve, visit):
    """Opens the answers of the first model in the last round of a data file, at a width."""

    def open_at(data, width=1280, choices=""):
        visitor = visit(serve(data))
        visitor.resize(width)
        visitor.open(write_address(data) + choices)
        return visitor

    return open_at


def write_address(data):
    """The address of the list of the first model in the last round."""
    model = next(one for one in data["filters"] if one["key"] == "model")["values"][0]["key"]
    return f"#answers?model={quote(model, safe='')}&round={quote(data['rounds'][-1]['key'], safe='')}"


def write_choice(question="Q0", shop="INVENTED_tool_shop"):
    """What the address of an open answer has after that of its list."""
    return f"&answer_shop={quote(shop, safe='')}&answer={quote(question, safe='')}"


def find_panel(visitor):
    """The open answer."""
    return visitor.page.locator("#open-answer")


def test_a_link_gives_the_open_answer_to_somebody_else_and_one_back_closes_it_after_next_twice(
    open_list, browser, serve
):
    visitor = open_list(MANY)
    rows, panel = visitor.find_answers(), find_panel(visitor)
    listed = visitor.read_view()

    rows.first.get_by_role("cell", name="price").click()
    for place in ("2 of 31", "3 of 31"):
        panel.get_by_role("button", name="Next").click()
        expect(panel).to_contain_text(place)

    expect(panel.get_by_role("definition").first).to_have_text("1, 5 Jan 2027")
    address, view = visitor.read_address(), visitor.read_view(can_share=False)
    with browser.new_context(viewport={"width": 1280, "height": 800}) as context:
        other = Visitor(context.new_page(), serve(MANY))
        other.open(address)
        expect(find_panel(other).get_by_role("definition").first).to_be_visible()
        assert other.read_view(can_share=False) == view
        assert other.faults == []
    visitor.go_back()
    expect(panel).to_have_count(0)
    expect(rows).to_have_count(22)
    assert visitor.read_view() == listed


def test_with_the_keyboard_the_panel_follows_the_filtered_list_and_gives_the_focus_back_to_its_row(open_list):
    visitor = open_list(MANY, choices="&filter.result=right")
    page, panel = visitor.page, find_panel(visitor)
    links = visitor.find_answers().get_by_role("link")
    links.last.press("Enter")
    expect(panel).to_be_focused()
    expect(panel).to_contain_text("22 of 30")

    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    expect(panel.get_by_role("button", name="Next")).to_be_focused()
    page.keyboard.press("Enter")

    expect(panel).to_contain_text("23 of 30")
    expect(links).to_have_count(30)
    expect(panel.get_by_role("button", name="Next")).to_be_focused()
    expect(panel.get_by_role("heading", level=2)).to_have_text(links.nth(22).inner_text())
    expect(links.nth(22)).to_have_attribute("aria-current", "true")
    page.keyboard.press("Escape")
    expect(panel).to_have_count(0)
    expect(links.nth(22)).to_be_focused()
    visitor.expect_total("30 questions")


def test_next_reads_the_new_question_and_its_result_to_a_screen_reader_up_to_the_last_one(open_list):
    panel = find_panel(open_list(MANY, choices=write_choice("Q28")))
    button = panel.get_by_role("button", name="Next")

    button.press("Enter")
    expect(button).to_be_focused()
    expect(button).to_have_accessible_description("30 of 31 INVENTED question Q29 Right")
    button.press("Enter")

    expect(button).to_be_disabled()
    expect(panel).to_be_focused()
    expect(panel).to_have_accessible_name("INVENTED question Q30")
    expect(panel).to_have_accessible_description("Right 31 of 31")


def test_a_filter_changes_the_place_of_the_open_answer_then_closes_it_when_the_list_has_it_no_longer(open_list):
    visitor = open_list(MANY, choices=write_choice("Q1"))
    panel = find_panel(visitor)
    expect(panel).to_contain_text("2 of 31")
    expect(panel.get_by_role("button", name="Previous")).to_be_enabled()

    visitor.pick("Right")
    expect(panel).to_contain_text("1 of 30")
    expect(panel.get_by_role("button", name="Previous")).to_be_disabled()
    visitor.pick("Right")
    visitor.pick("Wrong or missing")

    expect(panel).to_have_count(0)
    expect(visitor.find_answers()).to_have_count(1)
    expect(visitor.find_option("Wrong or missing")).to_be_focused()
    visitor.expect_heard("Wrong or missing added. 1 question.")
    assert "answer=" not in visitor.read_address()


@pytest.mark.parametrize("choice", ["", "&all_questions=yes&filter.result=wrong"], ids=["common questions", "a filter"])
def test_a_link_to_an_answer_that_its_list_leaves_out_says_so_and_a_link_opens_it(open_list, choice):
    answers = [an_answer("Q1", **WRONG), an_answer("Q2", **RIGHT)]
    visitor = open_list(make_file(a_round(0, answers[0]), a_round(1, *answers)), choices=choice + write_choice("Q2"))
    expect(visitor.find_answers()).to_have_count(1)
    assert visitor.read_problem().startswith("The answer of this link is not in this list")

    visitor.page.get_by_role("link", name="Show it, with all the questions and no filter").click()

    expect(find_panel(visitor).get_by_role("heading", level=2)).to_have_text("INVENTED question Q2")
    expect(find_panel(visitor)).to_be_focused()
    expect(visitor.page.get_by_role("alert")).to_have_count(0)


def test_the_panel_holds_what_a_person_needs_to_judge_each_text_in_its_language(open_list):
    data = make_file(a_round(0, an_answer(**FRENCH, **provisional(1, ["price"])), shop_language="en"))
    data["questions"][0]["language"] = "fr"
    panel = find_panel(open_list(data, choices=write_choice("Q1")))

    expect(panel.get_by_role("heading", level=2)).to_have_text("Vous avez une perceuse ? (+1 message)")
    expect(panel).to_contain_text("Half of the answer, false price or total")
    expect(panel).to_contain_text("Graded by one AI alone, INVENTED/reader.")
    expect(panel.locator("[lang=fr]")).to_have_text(
        [
            "Vous avez une perceuse ?",
            "Vous avez une perceuse ?",
            "Oui.",
            "Pour du béton.",
            "Celle-ci.",
            "La Perceuse filaire [P1] coûte 60 €.",
            "Un autre outil [P2].",
        ]
    )
    expect(panel.locator("[lang=en]")).to_have_text(
        [
            "La perceuse filaire.",
            re.compile("Perceuse filaire.*64,83 €.*En stock"),
            "2 × Perceuse filaire = 129,66 €",
            "Perceuse filaire",
        ]
    )
    expect(panel).to_contain_text("It comes after the name of this card: Perceuse filaire")
    expect(panel).to_contain_text("[P2] stands for a product. It does not come after the name of a card.")
    expect(panel.get_by_role("listitem").filter(has_text="60 €")).to_contain_text("amount of money")
    expect(panel.get_by_role("definition")).to_have_text(["1, 5 Jan 2027", "INVENTED/small", "2.0 s", "$1.00"])


def test_an_answer_that_never_came_gives_its_error_after_the_messages_before_it(open_list):
    screen = "[customer] A drill?\nYes, this one.\n\n[customer] For stone?\n[no answer]"
    lost = a_failure(question="A drill?\nFor stone?\nAnd wood?", screen=screen, error="TimeoutError")
    panel = find_panel(open_list(make_file(a_round(0, an_answer(**lost))), choices=write_choice("Q1")))

    expect(panel.locator(".sign")).to_have_text("No answer came")
    expect(panel.locator(".screen p")).to_have_text(
        [
            "Customer: A drill?",
            "Yes, this one.",
            "Customer: For stone?",
            "No answer came: TimeoutError.",
            "Customer, with no answer: And wood?",
        ]
    )
    expect(panel.get_by_role("term")).to_have_text(["Round", "Model", "Wait"])


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_texts_with_html_are_shown_as_they_are_written_with_no_scroll_to_the_side(open_list, width):
    question = f"{MARKUP}\n{'long' * 20}?"
    hostile = an_answer(
        "Q1",
        question=question,
        question_key=MARKUP,
        screen=f"{MARKUP} {'x' * 90}\n  [card] {MARKUP} {'y' * 90} | {MARKUP} | {MARKUP} | {MARKUP}"
        f"\n  [delivery] https://carrier.example/{'d' * 90} | {MARKUP} | {'e' * 90}",
        removed_sentences=[f"{MARKUP} [P1] {'z' * 90}"],
        **provisional(2, grader=f"INVENTED/{MARKUP}"),
    )
    data = make_file(a_round(0, hostile, model_id=f"INVENTED/{MARKUP}", shop_id=MARKUP))
    visitor = open_list(data, width)
    visitor.find_answers().get_by_role("link").click()
    panel = find_panel(visitor)

    expect(panel.get_by_role("heading", level=2)).to_have_text(question)
    expect(panel.locator(".expected")).to_have_text(MARKUP)
    expect(panel.locator(".said")).to_have_text(f"{MARKUP} {'x' * 90}")
    expect(panel.locator(".message")).to_have_count(0)
    expect(panel.locator(".products b")).to_have_text(f"{MARKUP} {'y' * 90}")
    expect(panel.locator(".removed li")).to_contain_text(MARKUP)
    expect(panel.get_by_role("definition").nth(1)).to_have_text(f"INVENTED/{MARKUP}")
    expect(visitor.page.locator("main img")).to_have_count(0)
    record = panel.get_by_role("link", name="Full record")
    expect(record).to_have_attribute("href", "viewer/index.html#/logs/INVENTED-0/run0.json/samples/sample/Q1/1")
    assert visitor.sideways_scroll() <= 0


def test_on_a_phone_the_answer_takes_the_place_of_the_list_and_gives_it_back(open_list):
    visitor = open_list(MANY, 375)
    link = visitor.find_answers().get_by_role("link").nth(15)
    link.click()
    panel = find_panel(visitor)
    expect(panel).to_be_in_viewport()
    expect(visitor.page.get_by_role("table")).to_have_count(0)
    expect(visitor.page.get_by_role("heading", level=1)).to_have_count(1)
    assert visitor.read_place(panel)[0] >= 0

    panel.get_by_role("button", name="Back to the list").click()

    expect(link).to_be_focused()
    expect(link).to_be_in_viewport()


def test_on_a_phone_the_skip_link_gives_the_focus_to_the_open_answer_that_hides_the_title(open_list):
    visitor = open_list(MANY, 320)
    visitor.page.set_viewport_size({"width": 320, "height": 256})
    visitor.find_answers().get_by_role("link").nth(15).click()
    expect(find_panel(visitor)).to_be_visible()

    visitor.page.get_by_role("link", name="Skip to the content").focus()
    visitor.page.keyboard.press("Enter")

    panel = find_panel(visitor)
    expect(panel).to_be_focused()
    assert -1 <= visitor.read_place(panel)[0] < 256  # its top is in the window; the panel itself is taller
    assert visitor.read_focus()["height"] > 1


def test_each_try_has_its_grade_and_its_record_and_the_other_rounds_their_result(open_list):
    name = "Été 1/2"
    tries = [
        an_answer(name, **RIGHT),
        an_answer(name, attempt=2, screen="Another one.", **final(0, ["rule"])),
        an_answer(name, attempt=3),
    ]
    data = make_file(a_round(0, an_answer(name, **WRONG)), a_round(1, *tries))
    visitor = open_list(data, choices="&filter.result=right" + write_choice(name))
    panel = find_panel(visitor)
    parts = panel.locator("details")

    expect(parts.locator("summary")).to_contain_text(
        [
            re.compile("Try 1 of 3.*Right"),
            re.compile("Try 2 of 3.*Wrong or missing, false shop rule"),
            re.compile("Try 3 of 3.*Not graded"),
        ]
    )
    expect(parts.nth(1).get_by_text("Another one.")).to_be_hidden()
    parts.nth(1).locator("summary").click()
    expect(parts.nth(1).get_by_text("Another one.")).to_be_visible()
    expect(parts.nth(1)).to_contain_text("Graded by two AI graders.")
    expect(parts.nth(1).get_by_role("link", name="Full record")).to_have_attribute(
        "href", "viewer/index.html#/logs/INVENTED-1/run1.json/samples/sample/%C3%89t%C3%A9%201%2F2%20(try%202)/1"
    )

    panel.get_by_role("link", name="Round 1, 5 Jan 2027").click()

    expect(panel.get_by_role("definition").first).to_have_text("1, 5 Jan 2027")
    expect(panel.locator(".sign").first).to_have_text("Wrong or missing")
    expect(visitor.find_option("Round 1, 5 Jan 2027")).to_be_checked()
    expect(visitor.find_option("Right")).not_to_be_checked()


def test_the_other_rounds_are_all_those_that_asked_the_question_whatever_the_view_keeps(open_list):
    asked = [("Q1", "Q2"), ("Q1",), ("Q1", "Q2")]
    data = make_file(*(a_round(day, *[an_answer(name, **RIGHT) for name in some]) for day, some in enumerate(asked)))
    only_this_round = f"&filter.round={quote(data['rounds'][-1]['key'], safe='')}"
    panel = find_panel(open_list(data, choices=only_this_round + write_choice("Q2")))
    others = panel.locator(".other-rounds").get_by_role("link")

    expect(others).to_have_text(["Round 1, 5 Jan 2027"])
    others.click()

    expect(panel.get_by_role("definition").first).to_have_text("1, 5 Jan 2027")
    expect(others).to_have_text(["Round 3, 7 Jan 2027"])


def test_a_link_to_another_round_keeps_the_focus_in_the_panel(open_list):
    data = make_file(a_round(0, an_answer("Q1", **RIGHT)), a_round(1, an_answer("Q1", **RIGHT)))
    panel = find_panel(open_list(data, choices=write_choice("Q1")))
    panel.get_by_role("link", name="Round 1, 5 Jan 2027").press("Enter")
    expect(panel.get_by_role("definition").first).to_have_text("1, 5 Jan 2027")
    expect(panel).to_be_focused()


@pytest.mark.parametrize("file", ["answer-content.js", "answer-content.css"])
def test_an_answer_whose_content_does_not_load_says_so_and_still_closes(page, serve, file):
    visitor = Visitor(page, serve(MANY))
    page.route(f"**/{file}", lambda route: route.abort())
    visitor.open(write_address(MANY) + write_choice())
    panel = find_panel(visitor)
    expect(panel.get_by_role("alert")).to_have_text("This answer could not be shown. Reload the page to try again.")

    panel.get_by_role("button", name="Next").click()
    expect(panel).to_contain_text("2 of 31")
    panel.get_by_role("button", name="Close").click()

    expect(visitor.find_answers()).to_have_count(22)
    expect(panel).to_have_count(0)


def test_the_link_to_an_answer_is_copied(open_list, context):
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    visitor = open_list(MANY, choices=write_choice())
    visitor.page.get_by_role("button", name="Copy the link").click()
    expect(visitor.page.get_by_text("The link is copied.")).to_be_visible()
    assert visitor.page.evaluate("navigator.clipboard.readText()") == visitor.page.url


def test_in_the_frame_of_hugging_face_a_refused_copy_gives_the_address_of_the_page_selected(page, serve):
    address = write_address(MANY) + write_choice()
    framed = open_in_frame(page, serve(MANY), "https://huggingface.co", address)

    framed.get_by_role("button", name="Copy the link").click()

    link = framed.get_by_role("textbox", name="The browser refused the copy. The link is")
    expect(link).to_have_value(f"{FRAMED}{address}")
    assert link.evaluate("one => one.value.slice(one.selectionStart, one.selectionEnd)") == link.input_value()


@pytest.mark.parametrize(
    ("languages", "read_in_french"),
    [
        (("fr",), ["Prix sur devis", "En stock", "Moins cher des 2", "Livraison", re.compile("Relais.*3 jours")]),
        ((), []),
    ],
    ids=["the program wrote in French in an English shop", "a run before 1.9.0 keeps the language of the shop"],
)
def test_the_lines_of_the_program_have_the_language_it_wrote_them_in_and_the_rest_that_of_the_shop(
    open_list, languages, read_in_french
):
    screen = (
        "Yes.\n  [card] Drill | Prix sur devis | En stock | Moins cher des 2\n  [safety] Wear gloves\n"
        "  [total] 1 × Drill = 64,83 €\n"
        "  [delivery] Livraison\n  [delivery] Relais | 4,50 € | 3 jours\n  [shop] The shop is open"
    )
    data = make_file(a_round(0, an_answer(screen=screen, languages=languages), shop_language="en"))
    panel = find_panel(open_list(data, choices=write_choice("Q1")))

    expect(panel.locator("[lang=fr]")).to_have_text(read_in_french)
    expect(panel.locator(".products")).to_have_attribute("lang", "en")
    expect(panel.locator(".added")).to_have_attribute("lang", "en")
