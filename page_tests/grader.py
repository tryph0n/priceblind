"""What a person who grades does and reads on the page noter.html. A new layout changes this file, and not each test."""

from playwright.sync_api import expect

from page_tests.visitor import Visitor


class Grader(Visitor):
    """A visitor of the page to grade, which is in French."""

    def open(self, address=""):
        """Open the page, at an address such as "#12", and wait until its title is there."""
        self.page.goto(f"{self.base}noter.html{address}")
        expect(self.page.get_by_role("heading", level=1)).to_be_visible()

    def press(self, name):
        """Click the button with this name."""
        self.page.get_by_role("button", name=name, exact=True).click()

    def expect_at(self, number, question):
        """Wait until this answer is on the screen, with the focus on its question."""
        title = self.page.get_by_role("heading", level=1, name=f"Réponse {number}. {question}")
        expect(title).to_be_focused()
        assert self.read_address() == f"#{number}"
