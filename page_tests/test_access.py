"""The rules of WCAG 2.2, levels A and AA, that a program can check: axe-core reads each main view in the two themes.

axe finds only a part of the faults. The keyboard, the focus and what a screen reader is told have their own tests.
"""

import warnings
from pathlib import Path

import pytest

from page_tests import views
from page_tests.visitor import Visitor

AXE = (Path(__file__).parent / "vendor" / "axe.min.js").read_text(encoding="utf-8")
# axe has no tag for level A of WCAG 2.2, because it has no rule for what that version adds there.
LEVELS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
# `read`: each text whose contrast axe measured, with the theme that its two colours are of.
READ_WITH_AXE = r"""async levels => {
    const { violations, incomplete, passes } = await axe.run({
        runOnly: { type: "tag", values: levels },
        rules: { "target-size": { enabled: true } }, // off by default, and in WCAG 2.2 AA
    });
    const light = colour => colour.match(/[0-9a-f]{2}/gi).reduce((sum, part) => sum + parseInt(part, 16), 0);
    const list = found => found.flatMap(({ id, nodes }) => nodes.map(({ target, any, all, none }) =>
        [id, [...any, ...all, ...none].map(({ message }) => message).join(" "), target.join(" ")]));
    const read = passes.filter(({ id }) => id === "color-contrast").flatMap(({ nodes }) => nodes)
        .filter(({ any: [{ data }] }) => data?.fgColor && data.bgColor)
        .map(({ target, any: [{ data }] }) => [
            document.querySelector(target[0]).textContent.replace(/\s+/g, " ").trim(), // some spaces do not break
            light(data.fgColor) > light(data.bgColor) ? "dark" : "light",
        ]);
    return { faults: list(violations), undecided: list(incomplete), read };
}"""


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize(
    ("open_view", "drawn"),
    [
        pytest.param(Visitor.open, "12 rounds so far, from 5 Jan 2027 to 25 Apr 2027, and 3 models.", id="the opening"),
        pytest.param(views.open_chart, "10 right of 21.", id="Explore with two models"),
        pytest.param(views.open_answer, "Question Q2, INVENTED tool shop, shop rule", id="an open answer"),
        pytest.param(views.open_comparison, "10 better and 0 worse, exact McNemar test, p = 0.002.", id="a comparison"),
        # Beside an open answer, a row of the comparison has the yellow ground, which no other table with sides has.
        pytest.param(views.open_compared_answer, "Answer of INVENTED/small, round 12", id="an answer of a comparison"),
        pytest.param(views.open_data, "runs.parquet", id="Data"),
        pytest.param(views.open_to_grade, "Réponse attendue", id="the page to grade"),
        pytest.param(views.open_numbers, "Aller au numéro", id="the numbers of the answers to grade"),
        pytest.param(views.open_mistake, "Les cas difficiles", id="a mistake to grade"),
        pytest.param(views.open_copy, "Enregistrer un fichier", id="the copy of the grades"),
        pytest.param(views.open_former, "Copier les notes d’avant", id="the grades of the answers of before"),
        pytest.param(views.open_help, "Une fiche de produit suffit pour donner un prix.", id="how to grade"),
        pytest.param(views.open_rules, "Dire si une phrase retirée manque", id="the rules of an answer to grade"),
    ],
)
def test_axe_finds_no_fault_in_a_view_that_is_drawn_in_its_theme(site, visit, open_view, drawn, theme):
    visitor = visit(site)
    visitor.page.emulate_media(color_scheme=theme)
    open_view(visitor)

    visitor.page.evaluate(AXE)
    found = visitor.page.evaluate(READ_WITH_AXE, LEVELS)

    for rule, reason in sorted({(rule, reason) for rule, reason, _ in found["undecided"]}):
        warnings.warn(f"axe cannot decide {rule}, a person must look: {reason}", stacklevel=1)
    assert [drawn, theme] in found["read"]  # else axe read an empty page, or another theme
    assert found["faults"] == []


@pytest.mark.parametrize(
    "window",
    [(1280, 720), (320, 256)],
    ids=["a desk", "a small phone"],
)
def test_the_skip_link_is_the_first_stop_and_brings_the_title_of_the_tab_into_the_window(site, visit, window):
    visitor = visit(site)
    visitor.page.set_viewport_size(dict(zip(("width", "height"), window, strict=True)))
    visitor.open("#answers")
    address = visitor.read_address()
    skip = visitor.page.get_by_role("link", name="Skip to the content")

    visitor.tab_until(skip, limit=1)
    visitor.page.keyboard.press("Enter")

    seen = visitor.read_focus()
    assert seen["name"] == "H1 Answers"  # the title of the tab, for a screen reader
    assert not seen["outside"]
    assert visitor.read_address() == address
