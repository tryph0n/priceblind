/* The Explore tab: the ticked models in one chart, and one point of it in words. It is the only screen that asks for the
 * chart library. A visitor who has a choice to make gets it once the first drawing is on the screen, because it is long to
 * load. With a link that already has a model, the chart asks for it at once.
 */

import { listChanges } from "../calc/changes.js";
import { findMeasure, findWay, ROUND } from "../calc/view.js";
import { drawChart, prepareLibrary } from "../parts/chart.js";
import { afterDrawing, el } from "../parts/dom.js";
import { drawPickList } from "../parts/pick-list.js";
import { say } from "../parts/words.js";
import { change } from "../state/change.js";
import { openChart } from "../state/chart.js";
import { describeBasis, drawBasis } from "./basis.js";
import { makeFigures } from "./chart-figures.js";
import { explainNoChart, listNotes } from "./chart-notes.js";
import { buildTicks } from "./choices.js";
import { drawPoint } from "./chosen-point.js";
import { makeScreen } from "./layout.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../parts/chart.js").LinesFigures} LinesFigures */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */

const screen = makeScreen({
  name: "explore",
  title: "explore.title",
  describeOpening: ({ words, rounds }) => [
    say(words, "explore.lead"),
    ...(rounds.length === 1 ? [say(words, "explore.one_round")] : []),
  ],
  buildChoice: buildTicks,
  drawResult,
});

/** @type {import("./frame.js").Screen} */
export const explore = {
  ...screen,
  draw: (...all) => {
    afterDrawing(prepareLibrary);
    return screen.draw(...all);
  },
};

/** The place of the chart. It stays from one drawing to the next, so that the lines never leave the screen. */
const place = el("div", { class: "lines" });
/** @type {((figures: LinesFigures) => void) | undefined} */
let redraw;

/**
 * The ticked models: what is measured and what it stands on, the chart with what it does not show by itself, then the
 * box of one point. When no question can be compared, no line has a point, and the head says it.
 * @param {Opened} opened
 * @param {State} state
 * @param {Show} show
 */
function drawResult(opened, state, show) {
  const { data } = opened;
  const { words } = data;
  const measure = findMeasure(data, state.measure);
  const chartView = openChart(opened, state);
  const { rest, title } = nameChart(data, state);
  const described = describeBasis(opened, state, chartView.chart);
  const basis = drawBasis(data, state, described);
  const unit = say(words, `explore.${measure.better}`, { unit: measure.unit });
  const head = [
    el("h1", {}, drawMeasures(data, state, show), rest),
    el("p", { class: "basis" }, [unit, ...(basis.length > 0 ? [" "] : [])].join(""), ...basis),
  ];
  if (described.isNoneCompared) return head;
  if (chartView.chart.reason) return [...head, el("p", { class: "aside" }, explainNoChart(data, state, chartView))];
  const changes = listChanges(opened, chartView.view.filters);
  const drawn = state.along === ROUND ? makeFigures(data, state, chartView, changes, title) : null;
  if (drawn && redraw) redraw(drawn.figures);
  else if (drawn) redraw = /** @type {typeof redraw} */ (drawChart(place, drawn.figures));
  const top = drawn?.isCut ? (drawn.figures.axis.steps.at(-1)?.text ?? null) : null;
  const notes = state.along === ROUND ? listNotes(data, state, chartView, top) : [];
  return [
    ...head,
    ...(drawn ? [place] : []),
    ...notes.map((note) => el("p", { class: "aside" }, note)),
    drawPoint(opened, state, chartView, changes, show),
  ];
}

/**
 * The title of the chart, and what comes in it after the measure: " over the rounds, one line for each model".
 * @param {Data} data
 * @param {State} state
 */
function nameChart(data, { measure, along, split_by }) {
  const way = findWay(data.along, along);
  const split = findWay(data.split_by, split_by);
  const rest = ` ${way}, ${say(data.words, "choices.each", { split })}`;
  return { rest, title: `${findMeasure(data, measure).label}${rest}` };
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
