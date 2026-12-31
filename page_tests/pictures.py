"""Takes eight pictures of the page, for a person to look at: the three tabs in the two themes, and two on a phone.

uv run --group page python -m page_tests.pictures

They go in test-results/pictures/. The CI keeps those of each run. Nothing compares them with older ones: a comparison
fails for each new version of a browser, and says nothing of the cause.
"""

from playwright.sync_api import sync_playwright

from page_tests import views
from page_tests.measure import WINDOW, serve_site
from page_tests.visitor import Visitor
from results_page import check_code, make_site

FOLDER = check_code.ROOT / "test-results" / "pictures"
PHONE = {"width": 375, "height": 800}
TABS = {"explore": views.open_chart, "answers": views.open_answer, "data": views.open_data}
PICTURES = [
    *[(name, "desk", WINDOW, theme) for name in TABS for theme in ("light", "dark")],
    ("explore", "phone", PHONE, "light"),
    ("answers", "phone", PHONE, "dark"),
]


def main():
    """Take each picture, of the whole height of the page, and print its file."""
    with serve_site(make_site.invented_data()) as (base, _), sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for name, device, window, theme in PICTURES:
            page = browser.new_page(viewport=window, color_scheme=theme)
            TABS[name](Visitor(page, base))
            file = FOLDER / f"{name}-{device}-{theme}.png"
            page.screenshot(path=file, full_page=True)
            page.close()
            print(file)
        browser.close()


if __name__ == "__main__":
    main()
