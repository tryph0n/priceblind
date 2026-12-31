"""The tab Data: the version that it links, the code that it gives, and what it says of the grades and of the runs."""

import re

import pytest
from playwright.sync_api import expect

from results_page import measures
from results_page.data import make_data
from results_page.invented.rows import a_run, an_answer, final, provisional

COMMIT = "0123456789" * 4
DATASET = "https://huggingface.co/datasets/sam-bot/priceblind-runs"


@pytest.fixture
def open_data(serve, visit):
    """Open the tab Data of a site with these rows. By default, one run with one question."""

    def open_tab(runs=None, answers=None, commit=None):
        data = make_data(runs or [a_run()], answers or [an_answer()], commit, grades=0)
        visitor = visit(serve(data))
        visitor.open("#data")
        return visitor.page, data

    return open_tab


def read_versions(page):
    """The addresses of the tab that name a version of the dataset."""
    links = page.locator("main a").evaluate_all("links => links.map(link => link.href)")
    return {link for link in links if link.startswith(f"{DATASET}/")}


def test_a_published_page_links_the_commit_of_its_data(open_data):
    page, _ = open_data(commit=COMMIT)
    expect(page.get_by_role("link", name="Commit 0123456", exact=True)).to_have_attribute(
        "href", f"{DATASET}/tree/{COMMIT}"
    )
    assert read_versions(page) == {
        f"{DATASET}/tree/{COMMIT}",
        f"{DATASET}/blob/{COMMIT}/LICENSE.md",
        *(f"{DATASET}/blob/{COMMIT}/tables/{name}.parquet" for name in ("runs", "answers", "grades")),
    }
    expect(page.get_by_role("main")).to_contain_text(f"version 0123456. Hugging Face. {DATASET}/tree/{COMMIT}")


def test_a_page_of_local_tables_says_so_and_links_no_version(open_data):
    page, _ = open_data()
    expect(page.get_by_role("main")).to_contain_text("They are in no version of the dataset.")
    assert read_versions(page) == {f"{DATASET}/blob/main/LICENSE.md"}


def test_its_last_link_opens_the_page_to_grade_in_a_tab_of_its_own(open_data):
    page, _ = open_data()
    link = page.get_by_role("main").get_by_role("link").last

    with page.expect_popup() as opened:
        link.click()

    expect(opened.value.get_by_role("heading", name="Rien à noter")).to_be_visible()


def test_on_a_phone_the_files_need_no_scroll_and_keep_the_heads_of_their_table(open_data):
    page, _ = open_data()
    page.set_viewport_size({"width": 320, "height": 800})
    files = page.get_by_role("region", name="Three files")
    assert files.evaluate("frame => frame.scrollWidth - frame.clientWidth") <= 0
    expect(files.get_by_role("table").get_by_role("columnheader")).to_have_count(4)
    expect(files).not_to_have_attribute("tabindex", "0")  # nothing to scroll, so no stop of the keyboard
    code = page.get_by_role("region", name="Load them")
    assert code.evaluate("frame => frame.scrollWidth - frame.clientWidth") <= 0  # a long line goes on, not cut
    expect(page.get_by_role("region", name="What it prints")).to_have_attribute("tabindex", "0")  # this one scrolls


def test_a_table_that_stops_scrolling_keeps_the_focus_until_it_leaves(open_data):
    page, _ = open_data()
    page.set_viewport_size({"width": 320, "height": 800})
    region = page.get_by_role("region", name="What it prints")
    expect(region).to_have_attribute("tabindex", "0")  # the page sees the new width a moment later
    region.focus()

    page.set_viewport_size({"width": 1280, "height": 800})  # all of it is in view now

    expect(region).to_be_focused()
    expect(region).to_have_attribute("tabindex", "-1")
    page.get_by_role("radio", name="SQL").focus()
    expect(region).not_to_have_attribute("tabindex", re.compile(".*"))


def test_a_table_that_scrolls_names_the_sides_that_hide_something_and_none_when_it_stops(open_data):
    page, _ = open_data()
    page.set_viewport_size({"width": 320, "height": 800})
    region = page.get_by_role("region", name="What it prints")
    expect(region).to_have_attribute("data-more", "right")  # at rest, nothing is hidden at the left

    region.evaluate("table => { table.scrollLeft = 20 }")
    expect(region).to_have_attribute("data-more", "left right")
    region.evaluate("table => { table.scrollLeft = table.scrollWidth }")
    expect(region).to_have_attribute("data-more", "left")
    region.evaluate("table => { table.scrollLeft = 0 }")
    expect(region).to_have_attribute("data-more", "right")
    page.set_viewport_size({"width": 1280, "height": 800})  # all of it is in view now
    expect(region).to_have_attribute("data-more", "")


def test_the_code_changes_to_sql_and_back(open_data):
    page, data = open_data()
    code = page.get_by_role("region", name="Load them")
    assert code.inner_text() == data["example"]["python"]
    page.get_by_role("radio", name="SQL").check()
    assert code.inner_text() == data["example"]["sql"]
    page.get_by_role("radio", name="Python").check()
    assert code.inner_text() == data["example"]["python"]


def test_a_measure_added_to_the_declarations_is_in_the_method(open_data, monkeypatch):
    added = measures.Measure(
        "poor", "INVENTED poor answers", measures.SHARE, "lower", "share_of_first", "result", ("half", "wrong")
    )
    monkeypatch.setattr(measures, "MEASURES", (*measures.MEASURES, added))
    page, _ = open_data()
    method = page.get_by_role("definition")
    expect(page.get_by_role("term").last).to_have_text("INVENTED poor answers")
    expect(method.nth(-2)).to_contain_text("first answer is marked “Half of the answer” or “Wrong or missing”.")
    expect(method.last).to_contain_text("final_result, provisional_result")


def test_the_measures_that_are_made_in_the_same_way_share_one_entry(open_data):
    page, _ = open_data()
    shared = page.locator("dt + dt + dt:text-is('Other false statement') + dd")
    expect(shared).to_contain_text("whose worst fault")


def test_each_run_that_is_left_out_is_there_with_its_reason(open_data):
    page, _ = open_data([a_run(), a_run("run2", 1, finished=False), a_run("run3", 2, mark="INVENTED mark")])
    runs = page.get_by_role("heading", name="Runs left out of the figures").locator("xpath=following-sibling::*")
    expect(runs.get_by_role("listitem")).to_have_text(
        [
            "INVENTED/small, INVENTED_tool_shop, 6 Jan 2027. It stopped before its last question",
            "INVENTED/small, INVENTED_tool_shop, 7 Jan 2027. Its program cannot be found again: INVENTED mark",
        ]
    )


def test_a_page_with_no_run_left_out_says_that_there_is_none(open_data):
    page, _ = open_data()
    expect(page.get_by_role("main")).to_contain_text("None: the figures count each run of the files.")


@pytest.mark.parametrize(
    ("grade", "said", "is_provisional"),
    [
        pytest.param({}, "Nobody graded these answers.", False, id="nobody"),
        pytest.param(final(2), "Who graded: Two AI graders, rule rrrrrrr.", False, id="a grade that counts"),
        pytest.param(provisional(2), "Who graded: INVENTED/reader (provisional).", True, id="a provisional grade"),
    ],
)
def test_the_page_says_who_graded_from_the_data(open_data, grade, said, is_provisional):
    page, _ = open_data(answers=[an_answer(**grade)])
    expect(page.get_by_text(said, exact=True)).to_be_visible()
    expect(page.get_by_text("A provisional grade comes from an AI model")).to_have_count(int(is_provisional))
