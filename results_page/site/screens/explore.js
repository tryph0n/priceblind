/* What Explore shows: the ticked models in one chart, and one point of it in words. It is the only tab that asks for the
 * chart library. A visitor who has a choice to make gets it once the first drawing is on the screen, because it is long to
 * load. With a link that already has a model, the chart asks for it at once.
 */

import { listChanges } from "../calc/changes.js";
import { findMeasure, findWay, KIND, ROUND } from "../calc/view.js";
import { drawChart } from "../parts/chart.js";
import { el } from "../parts/dom.js";
import { drawPickList } from "../parts/pick-list.js";
import { say } from "../parts/words.js";
import { change } from "../state/change.js";
import { openChart } from "../state/chart.js";
import { describeBasis, drawBasis } from "./basis.js";
import { makeFigures } from "./chart-figures.js";
import { explainNoChart, listNotes } from "./chart-notes.js";
import { drawPoint } from "./chosen-point.js";
import { drawKinds } from "./kinds.js";
import { drawMeasureTable } from "./measure-table.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../parts/chart.js").LinesFigures} LinesFigures */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */

export { prepareLibrary as prepare } from "../parts/chart.js";
export { sayQuestions } from "./basis.js";

/** The place of the chart. It stays from one drawing to the next, so that the lines never leave the screen. */
const place = el("div", { class: "lines" });
/** @type {((figures: LinesFigures) => void) | undefined} */
let redraw;

/**
 * The ticked models: what is measured and what it stands on, the chart with what it does not show by itself, the box of
 * one point, then every measure. When no question can be compared, no line has a point, and the head says it.
 * @param {Opened} opened
 * @param {State} state
 * @param {Show} show
 */
export function draw(opened, state, show) {
  const { data } = opened;
  const { words } = data;
  const measure = findMeasure(data, state.measure);
  const chartView = openChart(opened, state);
  const { each, title } = nameChart(data, state);
  const described = describeBasis(opened, state, chartView.chart);
  const basis = drawBasis(data, state, described);
  const unit = say(words, `explore.${measure.better}`, { unit: measure.unit });
  const head = [
    el(
      "h1",
      {},
      drawMeasures(data, state, show),
      " ",
      el("span", { class: "is-whole" }, drawWays(data, state, show), ","),
      ` ${each}`,
    ),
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
    ...(state.along === KIND ? [drawKinds(data, state, chartView, title, show)] : []),
    ...notes.map((note) => el("p", { class: "aside" }, note)),
    drawPoint(opened, state, chartView, changes, show),
    drawMeasureTable(opened, state, chartView),
  ];
}

/**
 * The title of the chart, and how it ends: "one line for each model".
 * @param {Data} data
 * @param {State} state
 */
function nameChart(data, { measure, along, split_by }) {
  const split = findWay(data.split_by, split_by);
  const each = say(data.words, along === KIND ? "choices.each_column" : "choices.each", { split });
  return { each, title: `${findMeasure(data, measure).label} ${findWay(data.along, along)}, ${each}` };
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
 * What the chart goes along: the rounds or the kinds, or another way that the address already has.
 * @param {Data} data
 * @param {State} state
 * @param {Show} show
 */
function drawWays(data, state, show) {
  const ways = data.along.filter(({ filter }) => [ROUND, KIND, state.along].includes(filter));
  const options = ways.map(({ filter, label }) => ({ value: filter, name: label }));
  const choose = (/** @type {string} */ along) => show(change(data, state, { along }));
  const { node } = drawPickList("along", say(data.words, "explore.along"), options, state.along, choose);
  node.classList.toggle("is-chosen", state.along !== ROUND);
  return node;
}
