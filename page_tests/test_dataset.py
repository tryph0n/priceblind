"""The tab Data: the version that it links, the code that it gives."""

import pytest
from playwright.sync_api import expect

from results_page.data import make_data
from results_page.invented.rows import a_run, an_answer

COMMIT = "0123456789" * 4
DATASET = "https://huggingface.co/datasets/sam-bot/priceblind-runs"


@pytest.fixture
def open_data(serve, visit):
    """Open the tab Data of a site with these rows. By default, one run with one question."""

    def open_tab(runs=None, answers=None, commit=None):
        data = make_data(runs or [a_run()], answers or [an_answer()], commit)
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


def test_the_code_changes_to_sql_and_back(open_data):
    page, data = open_data()
    code = page.get_by_role("region", name="Load them")
    assert code.inner_text() == data["example"]["python"]
    page.get_by_role("radio", name="SQL").check()
    assert code.inner_text() == data["example"]["sql"]
    page.get_by_role("radio", name="Python").check()
    assert code.inner_text() == data["example"]["python"]
