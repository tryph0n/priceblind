"""The address in a real browser: Back, Forward, a link that somebody sent, and the frame of Hugging Face."""

import pytest
from playwright.sync_api import expect

from page_tests.visitor import FRAMED, open_in_frame

VIEW = "?measure=cost&models=INVENTED%2Fsmall&mark.0=INVENTED%2Fsmall"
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
    framed = open_in_frame(page, site, host)
    page.evaluate(LISTEN)
    for tab in ("Answers", "Data"):
        framed.get_by_role("link", name=tab, exact=True).click()
        expect(framed.get_by_role("heading", level=1, name=tab)).to_be_visible()
    # The messages of one frame come in their order: once this one is there, all those of the page are.
    page.frame(url=f"{FRAMED}**").evaluate("parent.postMessage('end', '*')")
    page.wait_for_function("got.includes('end')")
    assert page.evaluate("got") == [*messages, "end"]
    page.unroute_all(behavior="ignoreErrors")  # the frame can still ask for a file when the test ends


def test_a_page_that_is_in_no_frame_sends_no_message(visit, page, site):
    page.add_init_script("window.sent = []; window.postMessage = (...message) => sent.push(message)")
    visitor = visit(site)
    visitor.open()
    visitor.go_to_tab("Answers")
    assert page.evaluate("sent") == []
