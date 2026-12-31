"""What a visitor does and reads on the page. A new layout changes this file, and not each test.

A visitor finds an element by its role and its name, as a person who uses the page does.
"""

from itertools import combinations
from urllib.parse import urlsplit

from playwright.sync_api import expect

READ_TEXTS = """place => [...place.querySelectorAll("svg text")]
    .filter(text => text.textContent && getComputedStyle(text).opacity !== "0")
    .map(text => ({
        said: text.textContent,
        weight: getComputedStyle(text).fontWeight,
        ...text.getBoundingClientRect().toJSON(),
    }))"""
READ_POINTS = """place => [...place.querySelectorAll("svg .mark-symbol path")].map(point => {
    const { left, right, top, bottom } = point.getBoundingClientRect();
    const look = point.getAttribute("fill") + point.getAttribute("stroke");
    return { look, x: (left + right) / 2, y: (top + bottom) / 2 };
})"""
READ_COLOURS = """place => [...place.querySelectorAll("svg path, svg text, svg line")]
    .flatMap(mark => [getComputedStyle(mark).fill, getComputedStyle(mark).stroke])
    .filter(colour => colour !== "none" && colour !== "rgba(0, 0, 0, 0)")"""

READ_INPUTS = """inputs => inputs.map(({ name, checked, disabled, ariaDisabled }) =>
    [name, checked, disabled, ariaDisabled])"""

# What a person sees of the focus: a ring on the element, or on the label or cell that holds a hidden box, and whether
# something else (a bar that stays) covers the middle of it.
READ_FOCUS = """() => {
    const here = document.activeElement;
    const holders = [here, here.closest("label, .cell")].filter(Boolean);
    const shown = holders.find(one => one.getBoundingClientRect().width > 0);
    const { left, right, top, bottom } = shown.getBoundingClientRect();
    const top_most = document.elementFromPoint((left + right) / 2, (top + bottom) / 2);
    const ring = holders.some(one => {
        const style = getComputedStyle(one);
        return style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0;
    });
    return {
        name: here.tagName + " " + (here.getAttribute("aria-label") || here.innerText || here.name).slice(0, 40),
        ring,
        covered: !shown.contains(top_most) && !top_most?.contains(shown),
        outside: top < -1 || bottom > innerHeight + 1,
        height: bottom - top,
    };
}"""

# The names are those of a real Space, and the test answers in their place: no request leaves the machine.
FRAMED = "https://invented-page.hf.space/"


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
        """Open the page, at an address that follows the site, and wait until its view is there."""
        self.page.goto(self.base + address)
        expect(self.page.get_by_text("Loading the rounds")).to_have_count(0)
        expect(self.page.get_by_text("Loading this part of the page")).to_have_count(0)

    def go_to_tab(self, name):
        """Click the tab with this name, and wait until it is the present one."""
        tab = self.page.get_by_role("link", name=name, exact=True)
        tab.click()
        expect(tab).to_have_attribute("aria-current", "page")
        expect(self.page.get_by_text("Loading this part of the page")).to_have_count(0)

    def find_row(self, name):
        """The row of the column with this name, or the cell of a round: "Round 1, 5 Jan 2027"."""
        return self.page.locator("label").filter(has=self.page.get_by_text(name, exact=True))

    def find_option(self, name):
        """The box or the round button of a row."""
        return self.find_row(name).locator("input")

    def pick(self, name):
        """Click a row."""
        self.find_row(name).click()

    def expect_number(self, name, number):
        """Wait until this number is beside the name of a row."""
        expect(self.find_row(name).locator(".note")).to_have_text(str(number))

    def expect_heard(self, text):
        """Wait until a screen reader is told this text."""
        expect(self.page.locator("p.unseen").and_(self.page.get_by_role("status"))).to_have_text(text)

    def read_view(self, can_share=True):
        """The address, the title of the window, the text of the page and the state of each box: what an undo gives.

        It waits for "Keep or share this view", which the page loads after the rest. An open answer does not have it,
        nor does a tab with nothing chosen.
        """
        expect(self.page.locator("#take-away")).to_have_count(1 if can_share else 0)
        texts = self.page.locator(".intro, .column, .result").all_inner_texts()
        inputs = self.page.locator("main input").evaluate_all(READ_INPUTS)
        return self.read_address(), self.page.title(), texts, inputs

    def expect_total(self, questions):
        """Wait until the column says that the choices give this number: "37 questions"."""
        expect(self.page.locator("#filters h2")).to_have_text(questions)

    def find_answers(self):
        """The rows of the list of Answers, without its heads."""
        return self.page.get_by_role("table", name="The answers").locator("tbody").get_by_role("row")

    def read_place(self, found):
        """The top and the bottom of an element in the window."""
        return found.evaluate("one => [one.getBoundingClientRect().top, one.getBoundingClientRect().bottom]")

    def go_back(self):
        """Use the Back button of the browser."""
        self.page.go_back()

    def go_forward(self):
        """Use the Forward button of the browser."""
        self.page.go_forward()

    def read_tab(self):
        """The name of the present tab."""
        return self.page.get_by_role("navigation").locator("[aria-current=page]").inner_text()

    def read_address(self):
        """The address of the view, from its "#"."""
        return "#" + urlsplit(self.page.url).fragment

    def read_problem(self):
        """The sentence that the page gives when it cannot draw the rounds, or follow a link."""
        return self.page.get_by_role("alert").inner_text()

    def read_focus(self):
        """The element with the focus: its name, a ring, covered or outside the window, and its height."""
        return self.page.evaluate(READ_FOCUS)

    def tab_until(self, found, key="Tab", limit=80):
        """Press Tab, or `key`, until the focus is on this element.

        Each stop on the way must show a ring, not be covered by something else and be in the window."""
        for _ in range(limit):
            self.page.keyboard.press(key)
            seen = self.read_focus()
            assert seen["ring"], f"no ring on {seen['name']!r}"
            assert not seen["covered"], f"{seen['name']!r} is under something else"
            assert not seen["outside"], f"{seen['name']!r} is out of the window"
            if found.evaluate("one => one === document.activeElement"):
                return
        raise AssertionError(f"the focus did not reach the element in {limit} presses of Tab")

    def resize(self, width, height=800):
        """Give the window this width, and this height, which is that of a phone by default."""
        self.page.set_viewport_size({"width": width, "height": height})

    def sideways_scroll(self):
        """How many pixels the page is wider than the window: 0 when it does not scroll to the side."""
        return self.page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


class ChartsVisitor(Visitor):
    """A visitor of the small page that draws the two forms of chart, `lines` and `shops`, with invented figures."""

    def open_charts(self, **answers):
        """Open the small page, choose what it draws, and wait until it is drawn."""
        self.open("invented/charts.html")
        self.answers = {"models": 4, "rounds": 8, "shops": 4, "chosen": "shown"}
        self.choose(**answers)

    def choose(self, **answers):
        """Change what the charts show, and wait until it is drawn: their labels say what they show."""
        for name, answer in answers.items():
            self.page.locator(f"select[name={name}]").select_option(str(answer))
        self.answers |= answers
        shown = "Invented shares of {models} models "
        for label in (shown + "over {rounds} rounds, chosen: {chosen}", shown + "in {shops} shops, chosen: {chosen}"):
            chart = self.page.get_by_role("img", name=label.format(**self.answers), exact=True)
            expect(chart).to_be_visible()

    def find_chart(self, form):
        """The place of the chart of this form."""
        return self.page.locator(f"#{form}")

    def wait_until_it_fits(self, form):
        """Wait until the drawing is as wide as its place, which follows the window at once."""
        place = self.find_chart(form)
        expect(place.locator("svg")).to_have_attribute("width", str(place.evaluate("place => place.clientWidth")))

    def read_texts(self, form):
        """The texts of a chart that can be seen, each with its weight and its box in the window."""
        return self.find_chart(form).evaluate(READ_TEXTS)

    def read_points(self, form):
        """The points of a chart, each with its look and the place of its middle in the window."""
        return self.find_chart(form).evaluate(READ_POINTS)

    def read_colours(self, form):
        """The colours that the browser gives to the marks and to the texts of a chart."""
        return set(self.find_chart(form).evaluate(READ_COLOURS))


def open_in_frame(page, site, host, address=""):
    """Open the site in the frame of a page of another site, as a Space is on huggingface.co."""
    frame = f'<!doctype html><iframe src="{FRAMED}{address}" title="page" width="1280" height="800"></iframe>'
    page.route(f"{host}/", lambda route: route.fulfill(content_type="text/html", body=frame))
    page.route(
        f"{FRAMED}**",
        lambda route: route.fulfill(response=route.fetch(url=route.request.url.replace(FRAMED, site))),
    )
    page.goto(f"{host}/")
    return page.frame_locator("iframe")


def find_covered(texts):
    """The pairs of texts that cover each other."""
    return [
        (one["said"], other["said"])
        for one, other in combinations(texts, 2)
        if one["left"] < other["right"]
        and other["left"] < one["right"]
        and one["top"] < other["bottom"]
        and other["top"] < one["bottom"]
    ]


def find_outside(texts, box):
    """The texts that go out of this box, by more than half a pixel."""
    return [
        text["said"]
        for text in texts
        if text["left"] < box["x"] - 0.5
        or text["right"] > box["x"] + box["width"] + 0.5
        or text["top"] < box["y"] - 0.5
        or text["bottom"] > box["y"] + box["height"] + 0.5
    ]
