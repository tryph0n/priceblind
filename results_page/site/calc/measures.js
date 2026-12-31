/* The figures of every measure, for the questions that the figures of a chart stand on. */

import { measureLines } from "./figure.js";
import { listGaps } from "./gaps.js";
import { groupBy, isCountable } from "./lines.js";
import { findFilter, findMeasure, leaveRepeats, ROUND } from "./view.js";

/** @typedef {import("../data/load.js").Measure} Measure */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./points.js").Chart} Chart */
/** @typedef {import("./view.js").View} View */

/** @typedef {import("./figure.js").Figure & { why: import("./gaps.js").Reason | null }} Told a figure, or why there is none */
/**
 * One line of a chart: its first round and its last one, but for the repeats, or its one round, or none when it has no
 * figure. `figures`: those of each measure, by its key, in the order of these rounds.
 * @typedef {{ line: string, rounds: string[], figures: Record<string, Told[]> }} Measured
 */

/**
 * Every measure for each line of a chart. All of them have the questions of the measure of the chart: with their own, a
 * round that nobody graded yet would give a cost of other questions than the share beside it.
 * @param {Opened} opened
 * @param {View} view the one of the chart
 * @param {Chart} chart
 * @param {string[]} lines those that the visitor asked for
 * @returns {Measured[]}
 */
export function measureAll(opened, view, chart, lines) {
  const { data } = opened;
  const drawn = findMeasure(data, view.measure);
  const { column } = findFilter(data, view.split_by);
  const counted = chart.asked.filter((one) => isCountable(drawn, one));
  const ofLines = groupBy(counted, column);
  return lines.map((line) => {
    const atRounds = groupBy(ofLines.get(line) ?? [], findFilter(data, ROUND).column);
    const asked = data.rounds.map(({ key }) => key).filter((key) => atRounds.has(key));
    const all = leaveRepeats(
      data,
      asked,
      (key) => key,
      (key) => measureLines(drawn, atRounds.get(key) ?? [], opened.answers).total > 0,
    );
    const rounds = all.length > 1 ? [all[0], all[all.length - 1]] : all;
    const figures = data.measures.map((measure) => [
      measure.key,
      rounds.map((round) => tell(opened, view, chart, measure, { line, round, asked: atRounds.get(round) ?? [] })),
    ]);
    return { line, rounds, figures: Object.fromEntries(figures) };
  });
}

/**
 * The figure of a measure for a line in a round. Without a value, the reason is the one that its own chart would give.
 * @param {Opened} opened
 * @param {View} view
 * @param {Chart} chart
 * @param {Measure} measure
 * @param {{ line: string, round: string, asked: QuestionLine[] }} of
 * @returns {Told}
 */
function tell(opened, view, chart, measure, { line, round, asked }) {
  const figure = measureLines(measure, asked, opened.answers);
  if (figure.value !== null) return { ...figure, why: null };
  const point = { ...figure, at: round, questions: asked.length, drawn: false, breaks: false };
  const ofMeasure = { ...view, along: ROUND, measure: measure.key };
  const [gap] = listGaps(
    opened,
    ofMeasure,
    { ...chart, lines: [{ key: line, points: [point] }] },
    { lines: [line], places: [round] },
  );
  return { ...figure, why: gap.why };
}
