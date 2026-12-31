"""The ways to the main views of the page, with the invented rounds, for what goes through all of them."""

from playwright.sync_api import expect

from page_tests.grader import Grader


def open_chart(visitor):
    """Explore, with two models."""
    visitor.open("#explore?models=INVENTED%2Fsmall&models=INVENTED%2Flarge")
    expect(visitor.page.locator(".lines svg").first).to_be_visible()


def open_answers(visitor):
    """Answers, with a model and its last round."""
    visitor.open("#answers?model=INVENTED%2Fsmall")
    visitor.pick("Round 12, 25 Apr 2027")
    expect(visitor.find_answers().first).to_be_visible()


def open_answer(visitor):
    """Answers, with the first answer of the list open."""
    open_answers(visitor)
    visitor.find_answers().first.get_by_role("link").click()
    expect(visitor.page.locator("#open-answer")).to_be_visible()


def open_comparison(visitor):
    """The last two rounds of a model, side by side."""
    open_answers(visitor)
    visitor.page.get_by_role("link", name="Compare with another round or model").click()
    expect(visitor.page.locator(".compared")).to_be_visible()


def open_compared_answer(visitor):
    """The same two rounds, with an answer open."""
    open_comparison(visitor)
    visitor.page.locator(".compared tbody a").first.click()
    expect(visitor.page.locator("#open-answer")).to_be_visible()


def open_to_grade(visitor):
    """The page to grade, with an answer that has a line of each kind under its products, and the place of a remark."""
    grader = Grader(visitor.page, visitor.base)
    grader.open("#5")
    grader.open_remarks()


def open_numbers(visitor):
    """The page to grade on a phone, with the list of the numbers over it and an answer of each state in it."""
    grader = Grader(visitor.page, visitor.base)
    grader.resize(390)
    grader.open("#2")
    grader.press("Complète")
    grader.press("Aucune erreur")
    grader.open("#4")
    grader.press("Partielle")
    grader.show_numbers()


def open_mistake(visitor):
    """The page to grade, with a mistake that is being told."""
    grader = Grader(visitor.page, visitor.base)
    grader.open("#4")
    grader.press("Partielle")
    grader.press("Une erreur")
    grader.tick("La moins chère")
    grader.tick("Perceuse filaire 650 W")
    grader.tick("Un montant faux")


def open_rules(visitor):
    """The page to grade, with the sentences of an answer on a rule of the shop, one of them marked."""
    grader = Grader(visitor.page, visitor.base)
    grader.open("#9")
    grader.press("Ratée")
    grader.press("Aucune erreur")
    grader.judge("Un pot ouvert", "Règle vraie")


def open_copy(visitor):
    """The page to grade, with the text to copy by hand after the browser refused to."""
    visitor.page.add_init_script("navigator.clipboard.writeText = () => Promise.reject(new Error('no'))")
    grader = Grader(visitor.page, visitor.base)
    grader.open("#1")
    grader.press("Complète")
    grader.press("Aucune erreur")
    grader.show_numbers()
    grader.press("Copier mes notes")


def open_help(visitor):
    """The page to grade, with the rule of grading over it."""
    grader = Grader(visitor.page, visitor.base)
    grader.open("#1")
    grader.press("Comment noter")


def open_former(visitor):
    """The page to grade, once other answers took the place of those that have grades."""
    grader = Grader(visitor.page, visitor.base)
    grader.open("#1")
    grader.press("Complète")
    grader.press("Aucune erreur")
    grader.change_set("0badcafe")
    grader.page.reload()


def open_data(visitor):
    """Data."""
    visitor.open("#data")
