/* What a chart does not show by itself, in sentences: why it has no line, a line has a hole or breaks, an axis is short. */

import { findFewest } from "../calc/points.js";
import { findLabel, findMeasure, isRepeat, MODEL, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { joinWords, say } from "../parts/words.js";
import { leadToFilter } from "./filters.js";
import { explainRepeat, namePlaces, sayFewerTries } from "./rounds.js";

/** @typedef {import("../calc/gaps.js").Reason} Reason */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/state.js").State} State */

/**
 * Why there is no chart, and what to choose to have one. When no question can be compared, the sentence under the title
 * says it (basis.js), so it is not among these reasons. The page does not choose some of the lines for the visitor: it
 * leads to their filter.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 */
export function explainNoChart(data, { split_by }, { chart, lines }) {
  const { words, limits } = data;
  if (chart.reason === "one model") return [say(words, "explore.one_model")];
  if (chart.reason === "no question") return [say(words, "explore.no_question")];
  const choose = say(words, "explore.choose_fewer", { most: limits.most_lines });
  const button = el("button", { type: "button", class: "as-link" }, choose);
  button.addEventListener("click", () => leadToFilter(split_by));
  return [say(words, `explore.many_${split_by}`, { number: lines.length }), " ", button];
}

/**
 * The sentences under a chart along the rounds or the shops.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {string | null} top the figure at the top of an axis that stops before 100%
 */
export function listNotes(data, state, { chart, gaps, lines, places }, top) {
  const { words } = data;
  const breaks = chart.lines.some(({ points }) => points.some((point) => point.breaks));
  return [
    ...(state.along === ROUND && data.rounds.length === 1 ? [say(words, "explore.first_round")] : []),
    ...(top === null ? [] : [say(words, "explore.cut_axis", { top })]),
    ...(breaks ? [say(words, "explore.breaks")] : []),
    ...listGapsOf(data, state, { chart, gaps, lines, places }),
    ...describeRepeats(data, state, { chart, places }),
  ];
}

/**
 * What each repeat is, among the rounds of the chart or of its numbers, and the models that have a figure there from
 * fewer tries.
 * @param {Data} data
 * @param {State} state
 * @param {Pick<ChartView, "chart" | "places">} chartView
 */
export function describeRepeats(data, { along, split_by, models, measure }, { chart, places }) {
  if (along !== ROUND) return [];
  return places
    .filter((at) => isRepeat(data, at))
    .map((at) => {
      const drawn = chart.lines.filter(({ points }) => points.some((point) => point.at === at && point.value !== null));
      const shown = split_by === MODEL ? drawn.map(({ key }) => key) : models;
      const fewer = drawn.length > 0 ? warnOfFewerTries(data, measure, at, shown, chart.series) : [];
      return [...explainRepeat(data, at, models), ...fewer].join(" ");
    });
}

/**
 * A warning for a figure of a repeat that can be lower because it had fewer tries. The faults alone are read over all
 * the tries, so the other measures have none.
 * @param {Data} data
 * @param {string} measure
 * @param {string} at the round
 * @param {string[]} models
 * @param {number | null} series of the chart
 */
export function warnOfFewerTries(data, measure, at, models, series) {
  const isOfFaults = findMeasure(data, measure).calculation === "share_of_worst";
  return isOfFaults ? sayFewerTries(data, at, models, series) : [];
}

/**
 * The words of a reason, as they come in brackets. A chart of one round names it: another round can have asked the line.
 * @param {Data} data
 * @param {Pick<State, "measure" | "along">} state
 * @param {Reason} why
 * @param {string | null} [round] the one of the chart
 */
export function nameReason(data, { measure, along }, why, round = null) {
  if (why === "not asked" && round !== null)
    return say(data.words, "explore.why_not_asked_in", { round: findLabel(data, ROUND, round) });
  const isFewGraded = why === "few" && findMeasure(data, measure).needs_grade;
  return say(data.words, `explore.why_${isFewGraded ? "few_graded" : why.replaceAll(" ", "_")}`, {
    fewest: findFewest(data.limits, along),
  });
}

/**
 * A sentence for each line that has no point somewhere, or for the lines that have the same holes for the same reasons.
 * When these are all the lines, it does not name them.
 * @param {Data} data
 * @param {State} state
 * @param {Pick<ChartView, "chart" | "gaps" | "lines" | "places">} chartView
 */
function listGapsOf(data, state, { chart, gaps, lines, places }) {
  const { along, split_by } = state;
  /** @type {Map<string, string[]>} */
  const said = new Map();
  for (const line of lines) {
    const missing = gaps.filter((gap) => gap.line === line);
    const holes = [...new Set(missing.map(({ why }) => why))].map((why) => {
      const at = missing.filter((gap) => gap.why === why).map((gap) => gap.at);
      const reason = nameReason(data, state, why, chart.round);
      const values = { places: namePlaces(data, along, places, at), why: reason };
      return say(data.words, "explore.hole", values);
    });
    const text = joinWords(holes);
    if (text) said.set(text, [...(said.get(text) ?? []), findLabel(data, split_by, line)]);
  }
  return [...said].map(([holes, names]) =>
    names.length === lines.length
      ? say(data.words, "explore.gap", { holes })
      : say(data.words, "explore.gap_of", { holes, names: joinWords(names) }),
  );
}
