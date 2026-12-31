/* The chart that the choices give, with its lines, its places and the point that the page shows in words. */

import { findSource } from "../calc/cells.js";
import { listChanges } from "../calc/changes.js";
import { listGaps } from "../calc/gaps.js";
import { makeLines } from "../calc/lines.js";
import { filterCounted } from "../calc/list.js";
import { findPoint, makeChart, weighPoint } from "../calc/points.js";
import { findMeasure, leaveRepeats, MODEL, ROUND, SHOP, SOURCE } from "../calc/view.js";
import { openRuns } from "../data/opened.js";
import { openAnswers } from "./change.js";
import { listShown } from "./lines.js";
import { dropAnswerFilters, makeView } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./state.js").State} State */
/** @typedef {import("../calc/changes.js").Change & { line: string }} LineChange what changed for one line of the chart */
/** @typedef {{ line: string, at: string }} Place one line at one place along the bottom */

/**
 * `lines` are those that the visitor asked for, in the order in which they came, and `places` those where a point can be.
 * `gaps`: where a line has no point, and why. `shown`: the place that the box under the chart describes.
 * @typedef {object} ChartView
 * @property {import("../calc/view.js").View} view
 * @property {import("../calc/points.js").Chart} chart
 * @property {string[]} lines
 * @property {string[]} places
 * @property {import("../calc/gaps.js").Gap[]} gaps
 * @property {Place} shown the point that the visitor chose, else the last round of the last line, the weakest line of the
 *   first kind, or the weakest point of the first shop that has one
 */

/**
 * @param {Opened} opened
 * @param {State} state one that has its choice
 * @returns {ChartView}
 */
export function openChart(opened, state) {
  const { data } = opened;
  const whole = makeView(data, state);
  const view = { ...whole, filters: dropAnswerFilters(data, whole.filters) };
  const made = makeChart(opened, view);
  const kept = { models: state.models, filters: view.filters };
  const [lines, asked] = [state.split_by, state.along].map((key) => listShown(data, kept, key));
  // A line without a point has its mark too, so it counts: another set of questions gives no fewer lines.
  const isTooMany = made.reason !== "one model" && lines.length > data.limits.most_lines;
  /** @type {import("../calc/points.js").Chart} */
  const chart = isTooMany ? { ...made, reason: "fewer lines", places: [], lines: [] } : made;
  // The kinds are in the order of the chart, the weakest first. A round without a point keeps its place among the others.
  const others = asked.filter((at) => !chart.places.includes(at));
  const places = view.along === ROUND ? asked : [...chart.places, ...others];
  const gaps = chart.reason ? [] : listGaps(opened, view, chart, { lines, places });
  return { view, chart, lines, places, gaps, shown: state.point ?? findUsual(data, view, chart, lines, places) };
}

/**
 * The last point drawn of the last line, but for the repeats, unless only they have a figure. Without one, the last place,
 * where the page says why. The kinds and the shops have no last one: it is the weakest line of the first kind, or the
 * weakest point of the first shop that has one, and the last of equal ones.
 * @param {import("../data/load.js").Data} data
 * @param {import("../calc/view.js").View} view
 * @param {import("../calc/points.js").Chart} chart
 * @param {string[]} lines
 * @param {string[]} places
 * @returns {Place}
 */
function findUsual(data, { along, measure: key }, chart, lines, places) {
  if (along !== ROUND) {
    const listDrawn = (/** @type {string} */ at) => lines.filter((line) => findPoint(chart, { line, at })?.drawn);
    const shop = along === SHOP ? places.find((place) => listDrawn(place).length > 0) : undefined;
    const at = shop ?? places[0];
    const weighed = shop === undefined ? lines : listDrawn(shop);
    const measure = findMeasure(data, key);
    const weigh = (/** @type {string} */ one) =>
      weighPoint(measure, findPoint(chart, { line: one, at }) ?? { value: null });
    return { line: weighed.reduce((one, other) => (weigh(other) <= weigh(one) ? other : one)), at };
  }
  const line = lines[lines.length - 1];
  const points = chart.lines.find(({ key }) => key === line)?.points ?? [];
  const own = leaveRepeats(
    data,
    points,
    ({ at }) => at,
    ({ total }) => total > 0,
  );
  const last = own.findLast(({ drawn }) => drawn) ?? own.at(-1);
  const others = leaveRepeats(data, places, (at) => at);
  return { line, at: last?.at ?? others[others.length - 1] };
}

/**
 * The ticked models that the one round of a chart did not ask, by the round that the chart shows for them alone. A chart
 * of one round never takes the last round of each model: two rounds can have two programs or other questions, and their
 * figures side by side would look like those of one test. Nothing for a model of which the filters keep no round.
 * @param {Opened} opened
 * @param {Pick<ChartView, "view" | "chart">} chartView
 * @returns {{ round: string, models: string[] }[]}
 */
export function listMissed(opened, { view, chart }) {
  if (chart.round === null) return [];
  const runs = openRuns(opened.data).filter(({ round }) => round === chart.round);
  /** @type {Map<string, string[]>} */
  const found = new Map();
  for (const model of view.filters[MODEL] ?? []) {
    if (runs.some(({ model_id }) => model_id === model)) continue;
    const { round } = makeLines(opened, { ...view, filters: { ...view.filters, [MODEL]: [model] } });
    if (round !== null) found.set(round, [...(found.get(round) ?? []), model]);
  }
  return [...found].map(([round, models]) => ({ round, models }));
}

/**
 * What changed for each line in each round. The line of a shop, or of a kind, has the changes of its own questions, not
 * all those of its model. Along the shops or the kinds there is one round, so nothing to compare.
 * @param {Opened} opened
 * @param {ChartView} chartView
 * @returns {LineChange[]}
 */
export function listLineChanges(opened, { view, lines }) {
  if (view.along !== ROUND) return [];
  return lines.flatMap((line) =>
    listChanges(opened, { ...view.filters, [view.split_by]: [line] }).map((change) => ({ ...change, line })),
  );
}

/**
 * The view of the answers behind a point: as many questions as its figure counts, read with the same grades.
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 * @param {Place} place
 */
export function openPoint(opened, state, chartView, place) {
  return openFigure(opened, { ...state, point: place }, chartView, { measure: state.measure });
}

/**
 * The view of the answers that a share counts, for one line in one round: as many questions as its count.
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 * @param {{ measure: string, line: string, round: string }} count
 */
export function openCount(opened, state, chartView, { measure, line, round }) {
  const filters = filterCounted(opened.data, measure);
  // Along the kinds, it is the count of all of them, and not of one point.
  const point = state.along === ROUND ? { line, at: round } : null;
  return openFigure(opened, { ...state, point }, chartView, { measure, line, filters });
}

/**
 * The answers behind a figure, read with the grades and the series of the chart.
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 * @param {{ measure: string, line?: string, filters?: State["filters"] }} figure
 */
function openFigure(opened, state, { chart }, { measure, line, filters = {} }) {
  const { data } = opened;
  const { source, series, round } = chart;
  const next = openAnswers(data, state, { line, round, series, filters });
  // The answers of one round are read by its own grader, when the visitor names none.
  const isOther = source !== null && findSource(opened, makeView(data, next).filters, next.round) !== source;
  if (!isOther || !findMeasure(data, measure).needs_grade) return next;
  return openAnswers(data, state, { line, round, series, filters: { ...filters, [SOURCE]: [source] } });
}
