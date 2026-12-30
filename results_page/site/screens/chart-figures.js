/* What a chart along the rounds needs to be drawn: its rounds, its lines and its axis, in the words of the page. */

import { makeAxis } from "../calc/axis.js";
import { writeFigure } from "../calc/figure.js";
import { findLabel, findMeasure, ROUND } from "../calc/view.js";
import { say } from "../parts/words.js";
import { findDay } from "./rounds.js";

/** @typedef {import("../calc/changes.js").Change} Change */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/state.js").State} State */

/**
 * The figures of the chart, and whether its axis stops before 100%. null: no line has a point to draw.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {Change[]} changes those of its models
 * @param {string} title what the chart shows
 */
export function makeFigures(data, state, chartView, changes, title) {
  const { chart, places, shown } = chartView;
  const measure = findMeasure(data, state.measure);
  const lines = chart.lines.flatMap(({ key, points }) => {
    const drawn = points.flatMap((point) =>
      point.drawn && point.value !== null ? [{ ...point, value: point.value }] : [],
    );
    if (drawn.length === 0) return [];
    const text = writeFigure(measure, data.limits, drawn[drawn.length - 1]) ?? "";
    return [{ key, name: findLabel(data, state.split_by, key), text, look: state.marks[key], points: drawn }];
  });
  if (lines.length === 0) return null;
  const { isCut, ...axis } = makeAxis(
    measure,
    Math.max(...lines.flatMap(({ points }) => points.map(({ high, value }) => high ?? value))),
  );
  const line = lines.findIndex(({ key, points }) => key === shown.line && points.some(({ at }) => at === shown.at));
  /** @type {import("../parts/chart.js").LinesFigures} */
  const figures = {
    form: "lines",
    label: describeChart(data, state, chartView, lines, title),
    rounds: places.map((at) => ({
      at,
      name: namePlace(data, ROUND, at),
      day: findDay(data, at, false), // the box under the chart gives the year
      changes: nameChanges(data, changes, at),
    })),
    lines,
    axis,
    meaning: {
      words: [say(data.words, "explore.changed_since"), say(data.words, "explore.round_before")],
      mark: say(data.words, "explore.mark"),
    },
    ...(line < 0 ? {} : { chosen: { line, at: shown.at, byReader: state.point !== null } }),
  };
  return { figures, isCut };
}

/**
 * The words of a place along the bottom: "round 8", or the name of a shop.
 * @param {Data} data
 * @param {string} along
 * @param {string} at
 */
export function namePlace(data, along, at) {
  const label = findLabel(data, along, at);
  return along === ROUND ? say(data.words, "choices.round_number", { number: label }) : label;
}

/**
 * What changed before a round, for one model or more: "program", "5 questions".
 * @param {Data} data
 * @param {Change[]} changes
 * @param {string} at
 */
function nameChanges({ words }, changes, at) {
  const here = changes.filter((change) => change.at === at);
  const named = [...new Set(here.flatMap((change) => change.words))];
  const { size } = new Set(here.flatMap(({ questions }) => Object.values(questions).flat()));
  const questions = size === 1 ? say(words, "choices.one_question") : say(words, "choices.questions", { number: size });
  return [...named.map((word) => say(words, `explore.change_${word}`)), ...(size === 0 ? [] : [questions])];
}

/**
 * The chart for a person who does not see it: its title, the last figure of each line, and the point that is shown.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {{ key: string, name: string, text: string, points: { at: string }[] }[]} drawn
 * @param {string} title
 */
function describeChart(data, { split_by, along }, { lines, shown }, drawn, title) {
  const { words } = data;
  const said = lines.map((key) => {
    const name = findLabel(data, split_by, key);
    const line = drawn.find((one) => one.key === key);
    if (!line) return say(words, "explore.no_line", { name });
    const place = namePlace(data, along, line.points[line.points.length - 1].at);
    return say(words, "explore.line", { name, figure: line.text, place });
  });
  const names = { name: findLabel(data, split_by, shown.line), place: namePlace(data, along, shown.at) };
  return `${title}. ${said.join("; ")}. ${say(words, "explore.shown", names)}.`;
}
