"""The two forms of the charts of the page, in Python with Altair, written as the JSON that Vega draws.

- lines: a measure over the rounds, one line for each model.
- shops: one round, one row for each shop, with the point and the range of each model.

A form is the look: the marks, their sizes, what is over what. It holds no figure, no colour and no name. The page gives
them each time that it draws, with the width of the chart (site/parts/chart.js), under the names that are here:

- The datasets, one row for each mark. A field `x_px` or `y_px` is a place in pixels, that the page works out so that
  no two texts cover each other.
- The parameters without a value: the colours of the theme, and what an axis shows.
- The parameters with a value are the sizes that the page needs to work out these places. It reads them in the form, so
  they are changed here only.

Altair describes a form for Vega-Lite, which makes from it the form that Vega draws. This is done here, once, and not in
the page: the result is always the same, and with Vega-Lite in the page the first chart came 0.2 s later.

After a change, `python -m results_page see` shows it, and `python -m results_page charts` writes the JSON to commit.
"""

from pathlib import Path

import altair as alt

COMMITTED = Path(__file__).with_name("site") / "charts"

TEXT, QUIET, GRID, PAGE = (alt.expr(name) for name in ("text", "quiet", "grid", "page"))
SIZE, STRONG = alt.expr("size"), alt.expr("strong")
POINT = {"size": 110, "strokeWidth": 1.5, "opacity": 1}
# On a phone the points of a round are close together. These are smaller there, so that no equal one hides another.
CLOSE_POINT = POINT | {
    "size": alt.expr(f"clamp(pow(1.75 * apart, 2), 16, {POINT['size']})"),
    "strokeWidth": alt.expr(f"min({POINT['strokeWidth']}, apart / 4)"),
}

# A colour, a shape and a place in pixels are drawn as the page gives them: Vega-Lite must not scale them.
COLOUR = alt.Stroke("colour:N", scale=None)
LOOK = {
    "shape": alt.Shape("shape:N", scale=None),
    "fill": alt.Fill("fill:N", scale=None),
    "stroke": alt.Stroke("edge:N", scale=None),
}
X_PX, Y_PX = alt.X("x_px:Q", scale=None, title=None), alt.Y("y_px:Q", scale=None, title=None)


def name_params(*names, **sizes):
    """The parameters of a form: those that the page fills, and the sizes that it reads."""
    # size: of each text. strong: the weight of a figure and of the name of a round. label_gap: from the plot to the
    # texts of the axis.
    common = {"size": 15, "strong": 600, "label_gap": 10}
    filled = [
        alt.param(name=name) for name in ("text", "quiet", "grid", "page", "limits", "steps", "step_texts", *names)
    ]
    return filled + [alt.param(name=name, value=value) for name, value in (common | sizes).items()]


def show_figures(channel, field, **axis):
    """The channel of the measure: its limits, its grid and the text of each step come from the page."""
    return channel(
        field,
        title=None,
        scale=alt.Scale(domain=alt.expr("limits"), nice=False),
        axis=alt.Axis(
            values=alt.expr("steps"),
            labelExpr="step_texts[datum.value]",
            labelColor=QUIET,
            labelFontSize=SIZE,
            labelPadding=alt.expr("label_gap"),
            gridColor=GRID,
            domain=False,
            ticks=False,
            **axis,
        ),
    )


def write_texts(data, x, align, colour=TEXT, weight=400):
    """One text for each row of this dataset."""
    marks = alt.Chart(alt.NamedData(data)).mark_text(
        align=align, baseline="middle", color=colour, fontSize=SIZE, fontWeight=weight
    )
    return marks.encode(x=x, y=Y_PX, text="text:N")


def describe_lines():
    """A measure over the rounds. Only the chosen point has its range, and the name of a line is at its end."""
    # The order of the rounds is given: that of the first layer would put the chosen round first.
    x = alt.X(
        "at:O",
        title=None,
        scale=alt.Scale(type="point", domain=alt.expr("rounds"), padding=0.5),
        axis=alt.Axis(labels=False, ticks=False, domainColor=QUIET),
    )
    aside = alt.XOffset("aside:Q", scale=None)  # equal points are side by side
    y = show_figures(alt.Y, "value:Q")
    points, chosen = alt.Chart(alt.NamedData("points")), alt.Chart(alt.NamedData("chosen"))
    ends, marks = alt.Chart(alt.NamedData("ends")), alt.Chart(alt.NamedData("marks"))
    caps = chosen.mark_tick(orient="horizontal", size=14, thickness=2, opacity=1, color=TEXT)
    band_width = alt.expr("max(14, min(36, width / length(rounds)))")  # never over the round before
    return alt.layer(
        chosen.mark_rect(width=band_width, color=alt.expr("band")).encode(x=x),
        points.mark_line(strokeWidth=2.25).encode(
            x=x, xOffset=aside, y=y, detail="path:N", stroke=COLOUR, strokeDash=alt.StrokeDash("dash:N", scale=None)
        ),
        ends.mark_rule(strokeWidth=1.25).encode(
            x=x, xOffset=aside, x2=alt.value(alt.expr("width + leader")), y=y, y2="name_value:Q", stroke=COLOUR
        ),
        chosen.mark_rule(strokeWidth=2, color=TEXT).encode(
            x=x, xOffset=aside, y=alt.Y("low:Q", title=None), y2="high:Q"
        ),
        caps.encode(x=x, xOffset=aside, y=alt.Y("low:Q", title=None)),
        caps.encode(x=x, xOffset=aside, y=alt.Y("high:Q", title=None)),
        chosen.mark_point(size=420, strokeWidth=2, opacity=1, stroke=TEXT, fill=alt.expr("ring")).encode(
            x=x, xOffset=aside, y=y
        ),
        points.mark_point(**CLOSE_POINT).encode(x=x, xOffset=aside, y=y, **LOOK),
        marks.mark_rule(strokeWidth=2, color=TEXT).encode(
            x=x, y=alt.value("height"), y2=alt.value(alt.expr("height + 8"))
        ),
        write_texts("names", X_PX, "left"),
        write_texts("figures", X_PX, "left", weight=STRONG),
        write_texts("round_names", x, "center", weight=STRONG),
        write_texts("days", x, "center", QUIET),
        write_texts("changes", x, "center"),
        write_texts("meaning", X_PX, "left", QUIET),
    ).add_params(*name_params("rounds", "apart", "band", "ring", least_height=260, leader=18))


def describe_shops():
    """One round, one row for each shop: the point of each line with its range, and its figure at the end."""
    points = alt.Chart(alt.NamedData("points"))
    x = show_figures(alt.X, "value:Q", orient="top", labelSeparation=8)
    # The height of a point in the row of a shop. It must follow `size`: with a larger text, the figures at the end of
    # the row cover each other.
    lane = 22
    band = alt.Chart(alt.NamedData("chosen")).mark_rect(color=alt.expr("band"))
    return alt.layer(
        band.encode(x=X_PX, x2=alt.value("width"), y=Y_PX, y2="end_px:Q"),
        alt.Chart(alt.NamedData("rows")).mark_rule(color=GRID).encode(x=X_PX, x2=alt.value("width"), y=Y_PX),
        points.mark_rule(strokeWidth=2).encode(x=alt.X("low:Q", title=None), x2="high:Q", y=Y_PX, stroke=COLOUR),
        points.mark_point(**POINT).encode(x=x, y=Y_PX, **LOOK),
        write_texts("names", X_PX, "left"),
        write_texts("figures", X_PX, "left", weight=STRONG),
    ).add_params(*name_params("band", lane=lane))


FORMS = {"lines": describe_lines, "shops": describe_shops}


def write_form(name):
    """The JSON of a form, as it is committed."""
    form = FORMS[name]().properties(width=600, height=260, autosize="none", background="transparent")
    return form.configure(aria=False).configure_view(stroke=None).to_json(format="vega") + "\n"


def write_charts(folder):
    """Write each form in this folder, which is made if it is not there."""
    folder.mkdir(exist_ok=True)
    for name in FORMS:
        (folder / f"{name}.json").write_text(write_form(name), encoding="utf-8")
