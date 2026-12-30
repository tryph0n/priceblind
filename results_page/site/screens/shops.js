/* The chart along the shops, for one round: the point of each line in each shop, with its range. Explore loads this file
 * when a visitor chooses the shops.
 */

import { makeAxis } from "../calc/axis.js";
import { writeFigure } from "../calc/figure.js";
import { findPoint } from "../calc/points.js";
import { findLabel, findMeasure, ROUND } from "../calc/view.js";
import { keepChart } from "../parts/chart.js";
import { el } from "../parts/dom.js";
import { nameQuestions } from "../parts/question-set.js";
import { say } from "../parts/words.js";
import { listNotes } from "./chart-notes.js";
import { drawLineName } from "./figure-table.js";

/** @typedef {import("../calc/points.js").Point} Point */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../parts/shops.js").ShopPoint} ShopPoint */

const drawChart = keepChart("plot");

/**
 * The round, the mark of each line, the chart, and what it does not show by itself.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {string} title what the chart shows
 */
export function drawShops(data, state, chartView, title) {
  const { chart, lines } = chartView;
  const drawn = makeShopFigures(data, state, chartView, title);
  const top = drawn?.isCut ? (drawn.figures.axis.steps.at(-1)?.text ?? null) : null;
  const round = say(data.words, "explore.one_round_of", { round: findLabel(data, ROUND, chart.round ?? "") });
  const names = lines.map((line) => el("li", {}, ...drawLineName(data, state, line)));
  return el(
    "div",
    { class: "shops" },
    el("p", { class: "aside" }, round),
    ...(drawn ? [el("ul", { class: "of-lines" }, ...names), drawChart(drawn.figures)] : []),
    ...listNotes(data, state, chartView, top).map((note) => el("p", { class: "aside" }, note)),
  );
}

/**
 * The figures of the chart, and whether its axis stops before 100%. null: no line has a point to draw.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {string} title
 */
export function makeShopFigures(data, state, { chart, lines, places, shown }, title) {
  const measure = findMeasure(data, state.measure);
  const shops = places.map((at) => {
    const points = lines.map((line) => findPoint(chart, { line, at }));
    const name = findLabel(data, state.along, at);
    if (!points.some((point) => point?.drawn))
      return { name, points: [{ look: state.marks[lines[0]], text: countShop(data, points) }] };
    return { name, points: points.map((point, index) => describePoint(data, state, lines[index], point)) };
  });
  const highest = shops.flatMap(({ points }) =>
    points.flatMap(({ value, high }) => (typeof value === "number" ? [high ?? value] : [])),
  );
  if (highest.length === 0) return null;
  const { isCut, ...axis } = makeAxis(measure, Math.max(...highest));
  const [shop, point] = [places.indexOf(shown.at), lines.indexOf(shown.line)];
  /** @type {import("../parts/chart.js").ShopsFigures} */
  const figures = {
    form: "shops",
    label: describeShops(data, state, lines, shops, title, shown),
    shops,
    axis,
    chosen: { shop, point, byReader: state.point !== null },
  };
  return { figures, isCut };
}

/**
 * The point of a line in a shop. With too few questions, it has only their number.
 * @param {Data} data
 * @param {State} state
 * @param {string} line
 * @param {Point | undefined} point
 * @returns {ShopPoint}
 */
function describePoint(data, { measure, marks }, line, point) {
  const look = marks[line];
  if (!point?.drawn || point.value === null) return { look, text: countShop(data, [point]) };
  const { value, low, high } = point;
  return { look, text: writeFigure(findMeasure(data, measure), data.limits, point) ?? "", value, low, high };
}

/**
 * Why a shop has no point: how many questions it has. One text for the shop, because the same number beside each line
 * says one fact several times.
 * @param {Data} data
 * @param {(Point | undefined)[]} points
 */
function countShop({ words }, points) {
  const totals = points.map((point) => point?.total ?? 0).filter((total) => total > 0);
  if (totals.length === 0) return say(words, "explore.no_point");
  const [first, last] = [Math.min(...totals), Math.max(...totals)];
  const most = nameQuestions(words, last);
  return first === last ? most : say(words, "explore.from_to", { first, last: most });
}

/**
 * The chart for a person who does not see it: its title, each shop with the figures of its lines, and the shown point.
 * @param {Data} data
 * @param {State} state
 * @param {string[]} lines
 * @param {{ name: string, points: ShopPoint[] }[]} shops
 * @param {string} title
 * @param {import("../state/chart.js").Place} shown
 */
function describeShops(data, { split_by, along }, lines, shops, title, shown) {
  const { words } = data;
  const nameLine = (/** @type {string} */ line) => findLabel(data, split_by, line);
  const said = shops.map(({ name, points }) => {
    const isCount = points.every(({ value }) => typeof value !== "number");
    const figures = points.map(({ text }, index) => (isCount ? text : `${nameLine(lines[index])} ${text}`));
    return `${name}: ${figures.join(", ")}`;
  });
  const names = { name: nameLine(shown.line), place: findLabel(data, along, shown.at) };
  return `${title}. ${said.join("; ")}. ${say(words, "explore.shown", names)}.`;
}
