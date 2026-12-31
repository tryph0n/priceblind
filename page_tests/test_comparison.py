"""Two rounds, or two models, in a browser: journey 6. The rules are in tests/test_page_compare.py, on plain values."""

from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from results_page.invented.rows import a_failure, a_round, an_answer, final, make_file
from results_page.invented.story import FLOWERS, LARGE, SMALL

RIGHT, HALF, WRONG = final(2), final(1), final(0)
DANGER, PRICE = final(0, ["danger"]), final(0, ["price"])
OTHER_WORDS = {"question": "INVENTED question in other words"}
OF_LARGE = {
    "model_id": LARGE,
    "model_asked": "large-1",
    "provider": "INVENTED other provider",
    "model_options": '{"max_tokens":2000}',
}
MEDIUM_EFFORT = '{"output_config":{"effort":"medium"}}'
# Each question of the two rounds: its name, then its grade in the older and in the newer one.
ASKED = [
    *[(f"worse-{number}", RIGHT, WRONG) for number in range(5)],
    ("worse-danger", RIGHT, DANGER),
    ("worse-price", RIGHT, PRICE),
    ("better", DANGER, RIGHT),
    ("moved", HALF, WRONG),
    ("moved-with-one-more-fault", PRICE, final(0, ["price", "danger"])),
    ("same-fault", DANGER, DANGER),
    *[(f"same-{number}", RIGHT, RIGHT) for number in range(2)],
]


def ask(place, *more):
    """The answers of one side to the questions that both were asked, and to its own ones."""
    return [an_answer(row[0], **row[place]) for row in ASKED] + list(more)


UNNAMED = {"model_served": None}  # the provider does not say which model answered
TWO_ROUNDS = make_file(
    a_round(1, *ask(1, an_answer("changed", **RIGHT), an_answer("gone", **WRONG))),
    a_round(2, *ask(2, an_answer("changed", **RIGHT | OTHER_WORDS), an_answer("new", **WRONG))),
)
TWO_MODELS = make_file(
    a_round(1, *ask(1, an_answer("of-small", **RIGHT))),
    a_round(1, *[one | UNNAMED for one in ask(2)], run_id="run-large", **OF_LARGE),
)
# About 50 characters, and no place to cut the last 40.
LONG_NAMES = [f"INVENTED/{model}_Large_Mixture_4_1T_A52B_Instruct_2703" for model in ("First", "Other")]
TWO_LONG_NAMES = make_file(
    a_round(1, *ask(1), model_id=LONG_NAMES[0]),
    a_round(1, *ask(2), run_id="run-other", **OF_LARGE | {"model_id": LONG_NAMES[1]}),
)


def link(data, first, against, choices=""):
    """The address of a comparison. A side: its model, and the number of its round."""
    (model, round_), (other, other_round) = [
        (name, data["rounds"][number - 1]["key"]) for name, number in (first, against)
    ]
    sides = f"model={quote(model, '')}&round={round_}&against_model={quote(other, '')}&against_round={other_round}"
    return f"#answers?{sides}{choices}"


@pytest.fixture
def open_comparison(serve, visit):
    """Opens the last round of a data file against the first one, or two other sides."""

    def open_at(data, first=(SMALL, 2), against=(SMALL, 1), choices="", width=1280):
        visitor = visit(serve(data))
        visitor.resize(width)
        visitor.open(link(data, first, against, choices))
        return visitor

    return open_at


def find_table(visitor):
    return visitor.page.get_by_role("table", name="The questions of the two sides")


def read_groups(visitor):
    """[(the head of a group, how many questions are under it)], with each group open."""
    for button in visitor.page.locator(".show-others").all()[::-1]:
        button.click()
    return [
        (" ".join(body.get_by_role("rowheader").inner_text().split()), body.get_by_role("row").count() - 1)
        for body in find_table(visitor).locator("tbody").all()
    ]


def test_from_the_chart_two_rounds_are_compared_and_each_count_is_the_number_of_its_rows(serve, visit):
    visitor = visit(serve(TWO_ROUNDS))
    visitor.open()
    visitor.pick(SMALL)
    visitor.page.get_by_role("link", name="Compare with round 1").click()

    expect(visitor.page.locator(".seen")).to_have_text(
        f"For {SMALL}, round 2, the newer of the two: 7 worse, 1 better, 2 moved and still not right, 3 the same,"
        " of 13 questions."
        " 3 with a new false or dangerous statement. "
    )
    expect(visitor.page.locator(".test")).to_have_text("Cannot tell: chance alone can give this.")
    heads = find_table(visitor).get_by_role("columnheader")
    expect(heads).to_have_text(["Question", "Shop", "Kind", f"{SMALL}, round 1", f"{SMALL}, round 2"])
    assert read_groups(visitor) == [
        ("7 worse 2 with a new false or dangerous statement", 7),
        ("1 better", 1),
        ("2 moved and still not right 1 with a new false or dangerous statement", 2),
        ("3 the same", 3),
        ("1 not compared: other words, or another expected answer", 1),
        ("1 not compared: new in round 2", 1),
        ("1 not compared: no longer asked in round 2", 1),
    ]


def test_the_page_names_the_side_that_is_worse_or_better_when_the_older_round_is_read(open_comparison):
    visitor = open_comparison(TWO_ROUNDS, first=(SMALL, 1), against=(SMALL, 2))
    expect(visitor.page.locator(".seen")).to_contain_text(
        f"For {SMALL}, round 2, the newer of the two: 7 worse, 1 better"
    )


def test_from_the_answers_two_models_of_one_round_are_compared_each_name_on_its_side(serve, visit):
    visitor = visit(serve(TWO_MODELS))
    visitor.open(f"#answers?model={LARGE}&round={TWO_MODELS['rounds'][0]['key']}")
    visitor.page.get_by_role("link", name="Compare with another round or model").click()

    figures = visitor.page.locator(".two-models tr")
    expect(figures.nth(0)).to_contain_text(f"{SMALL}, round 1 {LARGE}, round 1")
    expect(figures.nth(1)).to_have_text("Right answers9 of 133 of 13")
    expect(visitor.page.locator(".seen")).to_contain_text(f"For {LARGE}, round 1: 7 worse, 1 better")
    expect(visitor.page.locator(".seen")).to_contain_text(
        f"3 with a false or dangerous statement that {SMALL}, round 1, does not have"
    )
    row = find_table(visitor).get_by_role("row").filter(has_text="question better")
    expect(row.get_by_role("cell").nth(3)).to_contain_text("dangerous advice")
    expect(row.get_by_role("cell").nth(4)).to_contain_text("Right")
    assert read_groups(visitor)[-1] == (f"1 not compared: only {SMALL}, round 1, was asked", 1)


@pytest.mark.parametrize(
    ("of_small", "of_large", "said", "is_left_out"),
    [
        pytest.param([0.002], [0.0024], "$2.00$2.40", False, id="all known"),
        pytest.param([0.002, 0.05], [0.0024, None], "$2.00, on 1 of the 2$2.40, on 1 of the 2", True, id="one missing"),
        pytest.param([0.002, None], [None, None], "$2.00, on 1 of the 2no figure", False, id="none on one side"),
        pytest.param([0.002, None], [None, 0.05], "no figure to compare" * 2, True, id="none in common"),
    ],
)
def test_the_costs_of_two_models_are_read_on_the_same_questions(open_comparison, of_small, of_large, said, is_left_out):
    """In the second case the large model costs more for each question, and its one dear question failed."""
    small, large = [
        [
            an_answer(f"Q{place}", **(a_failure() if cost is None else {"cost_usd": cost}))
            for place, cost in enumerate(some)
        ]
        for some in (of_small, of_large)
    ]
    data = make_file(a_round(1, *small), a_round(1, *large, run_id="run-large", **OF_LARGE))
    visitor = open_comparison(data, first=(LARGE, 1), against=(SMALL, 1))
    row = visitor.page.locator(".two-models tr").filter(has_text="Cost of 1,000 questions")
    expect(row).to_have_text(f"Cost of 1,000 questions{said}")
    why = visitor.page.get_by_text("The cost counts only the questions whose cost is known for both models.")
    expect(why).to_have_count(int(is_left_out))


@pytest.mark.parametrize(
    ("newer", "why"),
    [
        pytest.param(final(0, graded_by="persons"), "were not graded in the same way", id="another source"),
        pytest.param(final(0, rule="s"), "with two different grading rules", id="another rule"),
        pytest.param({}, f"{SMALL}, round 2, has no grade yet", id="no grade"),
    ],
)
def test_two_sides_with_grades_that_do_not_go_together_say_why_and_count_nothing(open_comparison, newer, why):
    data = make_file(a_round(1, an_answer(**RIGHT)), a_round(2, an_answer(**newer)))
    visitor = open_comparison(data)

    expect(visitor.page.locator(".not-counted")).to_contain_text(why)
    expect(visitor.page.locator(".seen, .test")).to_have_count(0)
    assert read_groups(visitor) == [("1 asked on both sides", 1)]


def test_a_side_against_itself_is_refused_and_the_list_of_the_title_gives_the_way_out(open_comparison):
    visitor = open_comparison(TWO_ROUNDS, against=(SMALL, 2))
    expect(visitor.page.get_by_role("alert")).to_have_text(
        f"The two sides of the title are the same, {SMALL}, round 2. Choose another model or another round for one"
        " of them."
    )
    visitor.page.get_by_label("What they are compared with").select_option(label=f"{SMALL}, round\u00a01")
    expect(visitor.page.locator(".seen")).to_contain_text("7 worse")


def test_a_side_that_was_not_asked_these_questions_says_so_and_a_list_shows_why_in_grey(open_comparison):
    data = make_file(
        a_round(1, an_answer(**RIGHT)),
        a_round(1, an_answer(**RIGHT), run_id="run-large", shop_id=FLOWERS, **OF_LARGE),
        a_round(2, an_answer(**RIGHT)),
    )
    visitor = open_comparison(data, against=(LARGE, 1), choices="&filter.shop=INVENTED_tool_shop")
    expect(visitor.page.get_by_role("alert")).to_have_text(
        f"{LARGE}, round 1, was not asked the questions that are kept here. Choose another model or round for this"
        " side in the title. Or clear the filters"
    )
    sides = visitor.page.get_by_label("What they are compared with").get_by_role("option")
    expect(sides).to_have_text(
        [
            f"{LARGE}, round 2 (not asked in this round)",
            f"{LARGE}, round 1 (asked for other shops only)",
            f"{SMALL}, round 2 (the other side)",
            f"{SMALL}, round 1",
        ]
    )
    expect(sides.nth(0)).to_be_disabled()
    expect(sides.nth(3)).to_be_enabled()


def test_with_one_model_and_one_round_the_answers_say_what_a_comparison_needs(serve, visit):
    data = make_file(a_round(1, an_answer(**RIGHT)))
    visitor = visit(serve(data))
    visitor.open(f"#answers?model={SMALL}&round={data['rounds'][0]['key']}")
    expect(visitor.page.locator(".ways")).to_contain_text(
        "To compare these answers, another round or another model is needed."
    )
    expect(visitor.page.locator("#compare")).to_have_count(0)


@pytest.mark.parametrize(
    ("newer", "moved", "groups"),
    [
        pytest.param(HALF, 0, [("2 the same", 2)], id="all the same"),
        pytest.param(WRONG, 1, [("1 moved and still not right", 1), ("1 the same", 1)], id="one moved"),
    ],
)
def test_nothing_worse_and_nothing_better_is_said_and_moved_has_its_meaning(open_comparison, newer, moved, groups):
    same = an_answer("Q1", **RIGHT)
    data = make_file(a_round(1, same, an_answer("Q2", **HALF)), a_round(2, same, an_answer("Q2", **newer)))
    visitor = open_comparison(data)
    expect(visitor.page.locator(".seen")).to_contain_text(f"Nothing worse and nothing better: {moved} moved")
    expect(visitor.page.locator(".test")).to_have_count(0)
    expect(visitor.page.locator(".result .basis", has_text="Moved")).to_have_count(moved)
    assert read_groups(visitor) == groups


def test_a_try_that_nobody_graded_is_said_beside_what_the_other_one_has(open_comparison):
    tries = [an_answer("Q1", **PRICE), an_answer("Q1", attempt=2)]
    visitor = open_comparison(make_file(a_round(1, an_answer("Q1", **PRICE)), a_round(2, *tries)))
    assert read_groups(visitor) == [("1 the same", 1)]
    cells = find_table(visitor).get_by_role("row", name="INVENTED question Q1").get_by_role("cell")
    expect(cells.nth(4).locator(".sign")).to_contain_text("in 1 of 2 tries, another try was not read")


def test_a_round_button_changes_the_first_side_and_its_names_and_the_other_side_stays(open_comparison):
    data = make_file(*[a_round(day, an_answer(**grade)) for day, grade in enumerate([RIGHT, WRONG, HALF], 1)])
    visitor = open_comparison(data, first=(SMALL, 3))
    filters = visitor.page.locator("#filters")
    expect(filters).to_contain_text(f"Result, {SMALL}, round 3")
    visitor.expect_number("Half of the answer", 1)
    before = visitor.read_view()

    visitor.pick("2")
    expect(filters).to_contain_text(f"Result, {SMALL}, round 2")
    expect(filters).not_to_contain_text("round 3")
    heads = find_table(visitor).get_by_role("columnheader")
    expect(heads.nth(3)).to_have_text(f"{SMALL}, round 1")
    expect(heads.nth(4)).to_have_text(f"{SMALL}, round 2")
    visitor.expect_number("Wrong or missing", 1)

    visitor.pick("3")
    expect(filters).to_contain_text(f"Result, {SMALL}, round 3")
    visitor.expect_number("Half of the answer", 1)
    assert visitor.read_view() == before


def test_the_numbers_beside_the_filters_are_those_of_the_rows(open_comparison):
    """One of the 16 questions was asked on the other side alone."""
    visitor = open_comparison(TWO_ROUNDS)
    expect(visitor.page.locator("#filters h2")).to_have_text("16 questions")
    visitor.expect_number("Right", 4)
    visitor.pick("Right")
    assert sum(number for _, number in read_groups(visitor)) == 4


def test_a_row_opens_the_answer_of_the_first_side_and_its_link_that_of_the_other(open_comparison):
    visitor = open_comparison(TWO_ROUNDS)
    visitor.expect_number("Right", 4)
    listed = visitor.read_view()
    find_table(visitor).get_by_role("link", name="INVENTED question better", exact=True).click()
    panel = visitor.page.locator(".open-answer")
    expect(panel.locator(".whose")).to_have_text(f"Answer of {SMALL}, round 2")
    expect(panel.locator(".other-side")).to_contain_text("Wrong or missing, dangerous advice")

    panel.get_by_role("link", name="See the answer of").click()
    expect(panel.locator(".whose")).to_have_text(f"Answer of {SMALL}, round 1")
    panel.get_by_role("button", name="Close").click()
    expect(panel).to_have_count(0)
    visitor.expect_number("Right", 4)
    assert visitor.read_view() == listed


def test_a_question_that_is_no_longer_asked_opens_the_answer_of_the_other_side(open_comparison):
    visitor = open_comparison(TWO_ROUNDS)
    find_table(visitor).get_by_role("link", name="INVENTED question gone", exact=True).click()
    panel = visitor.page.locator(".open-answer")
    expect(panel.locator(".whose")).to_have_text(f"Answer of {SMALL}, round 1")
    expect(panel).to_contain_text(f"{SMALL}, round 2, was not asked this question.")
    expect(panel.get_by_role("link", name="See the answer of")).to_have_count(0)


CAN_MOVE = "We cannot see it. It can change with no notice."
SAME_VERSION = "The provider writes that this name always gives the same version."


@pytest.mark.parametrize(
    ("pinned", "said", "behind"),
    [
        pytest.param((False, False), "The provider can change what is behind the name.", [CAN_MOVE], id="can move"),
        pytest.param((True, True), SAME_VERSION, [f"We cannot see it. {SAME_VERSION}"], id="pinned"),
        pytest.param(
            (False, True),
            "The provider can change what is behind the name.",
            [CAN_MOVE, f"We cannot see it. {SAME_VERSION}"],
            id="pinned in one round only",
        ),
    ],
)
def test_the_same_settings_are_said_to_be_the_same_and_never_that_nothing_changed(
    open_comparison, pinned, said, behind
):
    older, newer = ({"program_sha256": "a" * 64, "model_pinned": one} for one in pinned)
    data = make_file(
        a_round(1, an_answer(**RIGHT), **older),
        a_round(2, an_answer(**RIGHT, model_served="small-2"), **newer),
    )
    visitor = open_comparison(data)
    result = visitor.page.locator(".result")
    expect(result).to_contain_text(
        f"The program, the name of the model and its settings are the same. {said} Not the same: model served."
    )
    expect(result).not_to_contain_text("othing changed")
    visitor.page.get_by_text("All the conditions", exact=True).click()
    row = visitor.page.get_by_role("row", name="What the provider runs behind this name")
    expect(row.get_by_role("cell")).to_have_text(behind)


@pytest.mark.parametrize(
    ("older", "said", "asked"),
    [
        pytest.param(
            {"api": "anthropic", "model_options": MEDIUM_EFFORT},
            "medium for round 1 and high for round 2. Nothing else is different on our side.",
            "in the format of Anthropic",
            id="only the effort",
        ),
        pytest.param(
            {"api": "openai", "model_options": "{}"},
            "not set by the run for round 1 and high for round 2. Also not the same: way of asking.",
            "in the format of OpenAI",
            id="the way of asking too",
        ),
    ],
)
def test_two_efforts_are_named_with_what_else_is_not_the_same_or_that_nothing_is(open_comparison, older, said, asked):
    newer = {"api": "anthropic", "model_options": MEDIUM_EFFORT.replace("medium", "high")}
    same = {"program_sha256": "a" * 64}
    visitor = open_comparison(
        make_file(a_round(1, an_answer(**RIGHT), **older | same), a_round(2, an_answer(**RIGHT), **newer | same))
    )
    expect(visitor.page.locator(".result")).to_contain_text(f"The effort of the model is not the same: {said}")
    visitor.page.get_by_text("All the conditions", exact=True).click()
    way = visitor.page.get_by_role("row", name="Way of asking").get_by_role("cell")
    expect(way.first).to_contain_text(asked)


def test_the_conditions_that_differ_come_first_and_an_answer_gives_those_of_its_round(open_comparison):
    visitor = open_comparison(TWO_MODELS, first=(LARGE, 1), against=(SMALL, 1))
    visitor.page.get_by_text("All the conditions", exact=True).click()
    names = visitor.page.locator(".conditions tbody").first.get_by_role("rowheader")
    assert names.all_inner_texts() == ["Not the same", "Model asked", "Options", "Provider", "Questions"]
    provider = visitor.page.get_by_role("row", name="Serving")
    expect(provider.get_by_role("cell")).to_have_text(["run by the provider", "run by the provider"])
    parts = visitor.page.locator(".conditions th[scope=rowgroup]")
    expect(parts).to_have_text(["Not the same", "Not known, so not compared", "The same"])

    find_table(visitor).get_by_role("link", name="INVENTED question better", exact=True).click()
    visitor.page.get_by_text("All the conditions of the round").click()
    asked = visitor.page.locator(".open-answer .conditions tr").filter(has_text="Model asked")
    expect(asked.get_by_role("cell")).to_have_text(["large-1"])


def test_a_filter_on_the_program_is_said_to_hold_for_the_first_side_alone(open_comparison):
    program = f"&filter.program={TWO_ROUNDS['runs'][1]['program_sha256']}"
    visitor = open_comparison(TWO_ROUNDS, choices=program)
    expect(visitor.page.locator(".result")).to_contain_text(
        f"The filter on program keeps answers of {SMALL}, round 2. It does not hold for {SMALL}, round 1."
    )


def test_a_shop_that_is_not_compared_is_not_in_the_conditions(open_comparison):
    """The other shop was asked one more question in the newer round, with another catalogue."""
    asked = [an_answer("Q1", **RIGHT), an_answer("Q2", **RIGHT)]
    data = make_file(
        *[a_round(day, asked[0], run_id=f"tools-{day}", program_sha256="a" * 64) for day in (1, 2)],
        a_round(1, asked[0], run_id="flowers-1", shop_id=FLOWERS, program_sha256="a" * 64),
        a_round(2, *asked, run_id="flowers-2", shop_id=FLOWERS, program_sha256="a" * 64, shop_sha256="e" * 64),
    )
    visitor = open_comparison(data)
    differ = visitor.page.locator(".basis").filter(has_text="The provider can change")
    expect(differ).to_contain_text("Not the same: shop catalogues and questions.")
    visitor.pick("INVENTED tool shop")
    expect(differ).to_be_visible()
    expect(differ).not_to_contain_text("Not the same")


@pytest.mark.webkit
@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_with_long_names_a_comparison_and_an_open_answer_do_not_scroll_to_the_side(open_comparison, width):
    first, against = [(name, 1) for name in LONG_NAMES]
    visitor = open_comparison(TWO_LONG_NAMES, first, against, width=width)
    visitor.page.get_by_text("All the conditions", exact=True).click()
    assert visitor.sideways_scroll() == 0
    find_table(visitor).get_by_role("link", name="INVENTED question better", exact=True).click()
    expect(visitor.page.locator(".open-answer")).to_be_visible()
    assert visitor.sideways_scroll() == 0


@pytest.mark.parametrize("width", [320, 1280])
def test_going_back_with_the_keyboard_the_buttons_that_show_more_rows_are_never_under_the_legend(
    open_comparison, width
):
    visitor = open_comparison(TWO_ROUNDS, width=width)
    buttons = visitor.page.locator(".show-others")
    assert buttons.count() == 2
    visitor.page.locator("summary").last.focus()

    for button in reversed(buttons.all()):
        visitor.tab_until(button, key="Shift+Tab")
