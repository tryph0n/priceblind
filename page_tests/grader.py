"""What a person who grades does and reads on the page noter.html. A new layout changes this file, and not each test."""

import re

from playwright.sync_api import expect

from page_tests.visitor import Visitor
from results_page import check_site
from results_page.data import pack, write_json
from results_page.invented.answers import tell_answers

READ_GRADE = """main => ({
    on: [...main.querySelectorAll(".open-answer :is([aria-pressed=true], input:checked)")].map(one => one.id),
    touched: [...main.querySelectorAll(".quotes li")].map(one => one.textContent),
})"""


class Grader(Visitor):
    """A visitor of the page to grade, which is in French."""

    def open(self, address=""):
        """Open the page, at an address such as "#12", and wait until its title is there."""
        self.page.goto(f"{self.base}noter.html{address}")
        expect(self.page.get_by_role("heading", level=1)).to_be_visible()

    def change_set(self, code):
        """From the next load, the site has another set to grade. Its answers are the same ones, the hardest case."""
        body = pack(write_json(tell_answers() | {"set": code}))
        self.page.route(f"**/{check_site.TO_GRADE}", lambda route: route.fulfill(body=body))

    def press(self, name):
        """Click the button with this name."""
        self.page.get_by_role("button", name=name, exact=True).click()

    def tick(self, name):
        """Click a box, or a part of the screen that can be touched, whose name begins so."""
        self.page.get_by_role("checkbox", name=re.compile(f"^{re.escape(name)}")).click()

    def type_keys(self, *keys):
        """Press keys, each one once the page takes them: it takes none just after an answer opened by itself."""
        for key in keys:
            expect(self.page.locator("main")).not_to_have_class(re.compile("is-just-open"))
            self.page.keyboard.press(key)

    def judge(self, sentence, name):
        """Say what a sentence of the AI is: "Règle vraie" or "Règle fausse"."""
        self.page.get_by_role("group", name=sentence).get_by_role("button", name=name).click()

    def expect_left(self, text):
        """Wait until the page says how many answers are left, in its bar or in its column."""
        expect(self.page.get_by_text(text).filter(visible=True)).to_have_count(1)

    def show_numbers(self):
        """Open the list of the numbers, which a wide window always shows."""
        if not self.page.locator(".hundred").is_visible():
            self.page.get_by_role("button", name="Voir les numéros").click()

    def read_numbers(self):
        """What the list of the numbers says of each answer, and the number of the one on the screen."""
        found = self.page.locator(".hundred button")
        names = [one.get_attribute("aria-label") for one in found.all()]
        return names, self.page.locator(".hundred [aria-current=true]").all_inner_texts()

    def open_remarks(self):
        """Open the place of the doubt and the remarks."""
        self.page.get_by_text("Un doute, une remarque", exact=True).click()

    def read_remarks(self):
        """The doubt, the remark on the answer and the one on the question, as the page shows them."""
        fields = [self.page.get_by_label(name) for name in ("Sur la réponse", "Sur la question")]
        return [self.page.get_by_label("J’ai un doute").is_checked(), *(field.input_value() for field in fields)]

    def read_grade(self):
        """What the page shows of the grade: each choice that is on, and the words that were touched."""
        return self.page.locator("main").evaluate(READ_GRADE)

    def expect_at(self, number, question):
        """Wait until this answer is on the screen, with the focus on its question."""
        title = self.page.get_by_role("heading", level=1, name=f"Réponse {number}. {question}")
        expect(title).to_be_focused()
        assert self.read_address() == f"#{number}"
