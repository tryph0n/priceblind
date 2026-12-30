"""What a visitor does and reads on the page. A new layout changes this file, and not each test.

A visitor finds an element by its role and its name, as a person who uses the page does.
"""

from urllib.parse import urlsplit

from playwright.sync_api import expect


class Visitor:
    """One browser page of the site at `base`, that remembers what a visitor must never see go wrong."""

    def __init__(self, page, base):
        """Start to listen: an error of the console, an error of the page and a request to another host are kept."""
        self.page = page
        self.base = base
        self.faults = []
        page.on("console", self.read_console)
        page.on("pageerror", lambda error: self.faults.append(f"error in the page: {error}"))
        page.on("request", self.read_request)

    def read_console(self, message):
        """Keep an error or a warning of the console."""
        if message.type in ("error", "warning"):
            self.faults.append(f"{message.type} in the console: {message.text}")

    def read_request(self, request):
        """Keep a request to another host than the site."""
        if urlsplit(request.url).netloc != urlsplit(self.base).netloc:
            self.faults.append(f"request to another host: {request.url}")

    def open(self, address=""):
        """Open the page, at an address that follows the site, and wait until the rounds are no longer loading."""
        self.page.goto(self.base + address)
        expect(self.page.get_by_role("status")).to_have_count(0)

    def go_to_tab(self, name):
        """Click the tab with this name, and wait for its title."""
        self.page.get_by_role("link", name=name, exact=True).click()
        expect(self.page.get_by_role("heading", level=1, name=name)).to_be_visible()

    def read_problem(self):
        """The sentence that the page gives when it cannot draw the rounds."""
        return self.page.get_by_role("alert").inner_text()

    def resize(self, width):
        """Give the window this width, with a height of a phone."""
        self.page.set_viewport_size({"width": width, "height": 800})

    def sideways_scroll(self):
        """How many pixels the page is wider than the window: 0 when it does not scroll to the side."""
        return self.page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
