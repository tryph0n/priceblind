"""The address in a real browser: Back, Forward, a link that somebody sent, and the frame of Hugging Face."""

import pytest
from playwright.sync_api import expect

VIEW = "?measure=cost&models=INVENTED%2Fsmall&mark.0=INVENTED%2Fsmall"
# The page has no choice to click but its tabs, so this shows states as a screen does.
FOLLOW = """async () => {
  const { start } = await import("/state/store.js");
  const data = await (await fetch("data.json")).json();
  start(data, (state, problems, show) => Object.assign(window, { seen: state, show }));
}"""
SHOW = "([choice, options]) => show({ ...seen, ...choice }, options)"
# The names are those of a real Space, and the test answers in their place: no request leaves the machine.
SPACE = "https://invented-page.hf.space/"
FRAME = f'<!doctype html><iframe src="{SPACE}" title="page"></iframe>'
LISTEN = "window.got = []; addEventListener('message', ({ data }) => got.push(data))"


def test_back_twice_then_forward_give_the_views_again(visit, site):
    visitor = visit(site)
    visitor.open(f"#explore{VIEW}")
    visitor.go_to_tab("Answers")
    reading = visitor.read_address()
    visitor.go_to_tab("Data")
    visitor.go_back()
    visitor.go_back()
    assert (visitor.read_tab(), visitor.read_address()) == ("Explore", f"#explore{VIEW}")
    visitor.go_forward()
    assert (visitor.read_tab(), visitor.read_address()) == ("Answers", reading)


def test_an_open_answer_closes_first_with_back_also_after_next(visit, site):
    visitor = visit(site)
    visitor.open("#answers?model=INVENTED%2Fsmall&round=0-INVENTED%2Fsmall-0-INVENTED_tool_shop")
    page = visitor.page
    page.evaluate(FOLLOW)
    listed = visitor.read_address()
    for question, options in [("Q0", {}), ("Q1", {"isStep": False})]:
        answer = {"shop_id": "INVENTED_tool_shop", "question_id": question, "is_against": False}
        page.evaluate(SHOW, [{"answer": answer}, options])
    assert page.evaluate("seen.answer.question_id") == "Q1"
    visitor.go_back()
    assert (visitor.read_tab(), visitor.read_address()) == ("Answers", listed)
    page.wait_for_function("seen.answer === null")


def test_a_link_with_an_unknown_model_says_so_as_text_until_the_next_choice(visit, site):
    visitor = visit(site)
    visitor.open("#explore?models=<img src=x onerror=alert(1)>&measure=cost")
    assert visitor.read_problem() == "This link names a model that is not in the data."
    visitor.go_to_tab("Data")
    assert visitor.read_address() == "#data?measure=cost"
    expect(visitor.page.get_by_role("alert")).to_have_count(0)


@pytest.mark.parametrize(
    ("host", "messages"),
    [
        pytest.param("https://huggingface.co", [{"hash": "#answers"}, {"hash": "#data"}], id="Hugging Face"),
        pytest.param("https://frame.example", [], id="another site"),
    ],
)
def test_only_hugging_face_gets_each_change_of_the_address_from_its_frame(page, site, host, messages):
    page.route(f"{host}/", lambda route: route.fulfill(content_type="text/html", body=FRAME))
    page.route(
        f"{SPACE}**",
        lambda route: route.fulfill(response=route.fetch(url=route.request.url.replace(SPACE, site))),
    )
    page.goto(f"{host}/")
    page.evaluate(LISTEN)
    framed = page.frame_locator("iframe")
    for tab in ("Answers", "Data"):
        framed.get_by_role("link", name=tab, exact=True).click()
        expect(framed.get_by_role("heading", level=1, name=tab)).to_be_visible()
    # The messages of one frame come in their order: once this one is there, all those of the page are.
    page.frame(url=f"{SPACE}**").evaluate("parent.postMessage('end', '*')")
    page.wait_for_function("got.includes('end')")
    assert page.evaluate("got") == [*messages, "end"]


def test_a_page_that_is_in_no_frame_sends_no_message(visit, page, site):
    page.add_init_script("window.sent = []; window.postMessage = (...message) => sent.push(message)")
    visitor = visit(site)
    visitor.open()
    visitor.go_to_tab("Answers")
    assert page.evaluate("sent") == []
