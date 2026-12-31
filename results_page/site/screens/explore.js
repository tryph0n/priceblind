/* What Explore shows: the ticked models in one chart, and one point of it in words. It is the only tab that needs the
 * chart library. A visitor who has a choice to make gets it once the first drawing is on the screen, because it is long to
 * load. With a link that already has a model, early.js asks for it before anything is drawn.
 */

import { findLabel, findMeasure, KIND, MODEL, ROUND } from "../calc/view.js";
import { keepChart, LOADING, NOT_DRAWN } from "../parts/chart.js";
import { el } from "../parts/dom.js";
import { drawPickList } from "../parts/pick-list.js";
import { joinWords, say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { listLineChanges, listMissed, openChart } from "../state/chart.js";
import { describeBasis, drawBasis } from "./basis.js";
import { makeFigures } from "./chart-figures.js";
import { explainNoChart, listNotes } from "./chart-notes.js";
import { drawPoint } from "./chosen-point.js";
import { drawCosts } from "./cost-table.js";
import { drawKinds } from "./kinds.js";
import { drawMeasureTable } from "./measure-table.js";
import { drawTab } from "./tab-content.js";
import { titleChart } from "./view-name.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */

export { prepareChart as prepare } from "../parts/chart.js";
export { sayQuestions } from "./basis.js";

const drawLines = keepChart("lines");
/** The screen of the shops, which comes the first time that a visitor chooses it. @type {typeof import("./shops.js").drawShops | undefined} */
let drawShops;

/**
 * The ticked models: what is measured and what it stands on, the chart or its numbers, the box of one point, what each
 * round cost, then every measure. When no question can be compared, no line has a point, and the head says it. When the
 * lines cannot be drawn, no figure stands on anything, so a sentence says what to choose and takes the place of all the
 * rest.
 * @param {Opened} opened
 * @param {State} state
 * @param {Show} show
 */
export function draw(opened, state, show) {
  const { data } = opened;
  const { words } = data;
  const measure = findMeasure(data, state.measure);
  const chartView = openChart(opened, state);
  const title = titleChart(data, state);
  const sayUnit = say(words, `explore.${measure.better}`, { unit: measure.unit });
  const unit = measure.calculation === "mean_of_1000" ? `${sayUnit} ${say(words, "explore.cost_set")}` : sayUnit;
  const heading = drawTitle(data, state, show);
  const meaning = drawMeaning(words, measure);
  const { reason } = chartView.chart;
  const why = reason && el("p", { class: "aside" }, ...explainNoChart(data, state, chartView));
  if (why && reason !== "no question") return [heading, meaning, el("p", { class: "basis" }, unit), why];
  const described = describeBasis(opened, state, chartView.chart);
  const basis = drawBasis(data, state, described);
  const under = el("p", { class: "basis" }, unit, ...(basis.length > 0 ? [" "] : []), ...basis);
  if (described.isNoneCompared) return [heading, meaning, under];
  if (why) return [heading, meaning, under, why];
  const changes = listLineChanges(opened, chartView);
  const drawView = () => {
    if (state.numbers) return drawTab("numbers", opened, state, show);
    if (state.along === KIND) return [drawKinds(data, state, chartView, title, show)];
    if (state.along === ROUND) return drawRounds(data, state, chartView, changes, title);
    return [openShops(data, state, chartView, title)];
  };
  return [
    heading,
    meaning,
    el("div", { class: "under-title" }, under, drawSwitch(data, state)),
    ...drawMissed(opened, state, chartView),
    ...drawView(),
    drawPoint(opened, state, chartView, changes, show),
    ...drawCosts(opened, state, chartView, changes),
    drawMeasureTable(opened, state, chartView),
    ...drawTab("take_away", opened, state, show),
  ];
}

/**
 * What a figure means for a reader who knows nothing of the test: what counts as right, when the chart measures it, and
 * that the shops are invented, so that nobody reads a mark of a real shop.
 * @param {Data["words"]} words
 * @param {import("../data/load.js").Measure} measure
 */
function drawMeaning(words, { key }) {
  const right = key === "right" ? [say(words, "explore.what_is_right")] : [];
  return el("p", { class: "meaning" }, [...right, say(words, "dataset.invented")].join(" "));
}

/**
 * The chart along the rounds, with what it does not show by itself.
 * @param {Data} data
 * @param {State} state
 * @param {import("../state/chart.js").ChartView} chartView
 * @param {import("../state/chart.js").LineChange[]} changes
 * @param {string} title
 */
function drawRounds(data, state, chartView, changes, title) {
  const drawn = makeFigures(data, state, chartView, changes, title);
  const top = drawn?.isCut ? (drawn.figures.axis.steps.at(-1)?.text ?? null) : null;
  const notes = listNotes(data, state, chartView, top);
  return [...(drawn ? [drawLines(drawn.figures)] : []), ...notes.map((note) => el("p", { class: "aside" }, note))];
}

/**
 * For a chart of one round: the ticked models that this round did not ask, with a link to the round that asked them.
 * @param {Opened} opened
 * @param {State} state
 * @param {import("../state/chart.js").ChartView} chartView
 */
function drawMissed(opened, state, chartView) {
  const { data } = opened;
  const number = (/** @type {string | null} */ round) => findLabel(data, ROUND, String(round));
  return listMissed(opened, chartView).map(({ round, models }) => {
    const names = joinWords(models.map((model) => findLabel(data, MODEL, model)));
    const said = say(data.words, "explore.missed", { round: number(chartView.chart.round), models: names });
    const href = write(data, change(data, state, { filters: { ...state.filters, [ROUND]: [round] } }));
    const link = el("a", { href }, say(data.words, "explore.show_missed", { round: number(round) }));
    return el("p", { class: "aside" }, said, " ", link, ".");
  });
}

/**
 * The chart along the shops. A sentence holds its place while its screen is on the way, and a newer choice takes this
 * sentence away, so a screen that comes late never covers what the visitor chose since.
 * @param {Data} data
 * @param {State} state
 * @param {import("../state/chart.js").ChartView} chartView
 * @param {string} title
 */
function openShops(data, state, chartView, title) {
  if (drawShops) return drawShops(data, state, chartView, title);
  const waiting = el("div", { class: "shops" }, el("p", { class: "loading" }, LOADING));
  import("./shops.js")
    .then((screen) => {
      drawShops = screen.drawShops;
      if (waiting.isConnected) waiting.replaceWith(drawShops(data, state, chartView, title));
    })
    .catch((problem) => {
      console.error(problem);
      waiting.replaceChildren(el("p", { role: "alert" }, NOT_DRAWN));
    });
  return waiting;
}

/**
 * The chart, or the table of its numbers. Both are links, so that each has its address.
 * @param {Data} data
 * @param {State} state
 */
function drawSwitch(data, state) {
  const drawLink = (/** @type {string} */ name, /** @type {boolean} */ numbers) => {
    const href = write(data, change(data, state, { numbers }));
    const link = el("a", { id: `view-${name}`, href }, say(data.words, `explore.view_${name}`));
    if (state.numbers === numbers) link.setAttribute("aria-current", "true");
    return link;
  };
  const label = say(data.words, "explore.view");
  return el(
    "div",
    { class: "switch", role: "group", "aria-label": label },
    drawLink("chart", false),
    drawLink("numbers", true),
  );
}

/**
 * The title: a sentence with three lists, the measure, what the chart goes along and what each line is.
 * @param {Data} data
 * @param {State} state
 * @param {Show} show
 */
function drawTitle(data, state, show) {
  const along = el("span", { class: "is-whole" }, drawWays(data, state, show, "along"), ",");
  const each = say(data.words, `choices.each_${state.along}`);
  const split = drawWays(data, state, show, "split_by");
  return el("h1", {}, drawMeasures(data, state, show), " ", along, ` ${each} `, split);
}

/**
 * The measure, as the first words of the title.
 * @param {Data} data
 * @param {State} state
 * @param {Show} show
 */
function drawMeasures(data, state, show) {
  const options = data.measures.map(({ key, label }) => ({ value: key, name: label }));
  const choose = (/** @type {string} */ measure) => show(change(data, state, { measure }));
  return drawPickList("measure", say(data.words, "explore.measure"), options, state.measure, choose).node;
}

/**
 * One of the two last lists of the title. The shops along the bottom, with one line for each shop, say nothing: what one
 * list has cannot be chosen in the other.
 * @param {Data} data
 * @param {State} state
 * @param {Show} show
 * @param {"along" | "split_by"} key
 */
function drawWays(data, state, show, key) {
  const { words, [key]: ways } = data;
  const taken = state[key === "along" ? "split_by" : "along"];
  const why = (/** @type {string} */ filter) => (filter === taken ? say(words, "explore.taken") : null);
  const options = ways.map(({ filter, label }) => ({ value: filter, name: label, why: why(filter) }));
  const choose = (/** @type {string} */ filter) => show(change(data, state, { [key]: filter }));
  const { node } = drawPickList(key, say(words, `explore.${key}`), options, state[key], choose);
  node.classList.toggle("is-chosen", state[key] !== ways[0].filter);
  return node;
}
