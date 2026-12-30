/* What a chart does not show by itself, in sentences: why it has no line, a line has a hole or breaks, an axis is short. */

import { findLabel, findWay } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { namePlace } from "./chart-figures.js";

/** @typedef {import("../calc/gaps.js").Reason} Reason */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/state.js").State} State */

/**
 * Why there is no chart, and what to choose to have one.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {boolean} hasQuestions do all the questions of each round give a chart?
 */
export function explainNoChart(data, state, { chart, lines }, hasQuestions) {
  const { words, limits } = data;
  if (chart.reason === "one model") {
    const split = findWay(data.split_by, state.split_by);
    return [say(words, "explore.one_model", { split })];
  }
  if (chart.reason === "fewer lines") {
    return [say(words, "explore.fewer_lines", { number: lines.length, most: limits.most_lines })];
  }
  if (!hasQuestions) return [say(words, "explore.no_question")];
  const href = write(data, change(data, state, { all_questions: true }));
  return [
    say(words, "explore.no_common_question"),
    " ",
    el("a", { id: "use-all", href }, say(words, "explore.use_all")),
    ".",
  ];
}

/**
 * The sentences under a chart along the rounds.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {string | null} top the figure at the top of an axis that stops before 100%
 */
export function listNotes(data, state, { chart, gaps, lines, places }, top) {
  const { words } = data;
  const breaks = chart.lines.some(({ points }) => points.some((point) => point.breaks));
  return [
    ...(data.rounds.length === 1 ? [say(words, "explore.first_round")] : []),
    ...(top === null ? [] : [say(words, "explore.cut_axis", { top })]),
    ...(breaks ? [say(words, "explore.breaks")] : []),
    ...listGapsOf(data, state, gaps, lines, places),
  ];
}

/**
 * The words of a reason, as they come in brackets.
 * @param {Data} data
 * @param {Reason} why
 */
export function nameReason({ words, limits }, why) {
  return say(words, `explore.why_${why.replaceAll(" ", "_")}`, limits);
}

/**
 * A sentence for each line that has no point somewhere, or for the lines that have the same holes for the same reasons.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView["gaps"]} gaps
 * @param {string[]} lines
 * @param {string[]} places
 */
function listGapsOf(data, { along, split_by }, gaps, lines, places) {
  /** @type {Map<string, string[]>} */
  const said = new Map();
  for (const line of lines) {
    const missing = gaps.filter((gap) => gap.line === line);
    const holes = [...new Set(missing.map(({ why }) => why))].map((why) => {
      const at = missing.filter((gap) => gap.why === why).map((gap) => gap.at);
      const values = { places: namePlaces(data, along, places, at), why: nameReason(data, why) };
      return say(data.words, "explore.hole", values);
    });
    const text = joinNames(holes);
    if (text) said.set(text, [...(said.get(text) ?? []), findLabel(data, split_by, line)]);
  }
  return [...said].map(([holes, names]) =>
    lines.length === 1
      ? say(data.words, "explore.gap", { holes })
      : say(data.words, "explore.gap_of", { holes, names: joinNames(names) }),
  );
}

/**
 * "round 3", or "rounds 1 to 5 and 8": three rounds that follow each other are written with the first and the last.
 * @param {Data} data
 * @param {string} along
 * @param {string[]} all the places of the chart
 * @param {string[]} some
 */
function namePlaces(data, along, all, some) {
  if (some.length === 1) return namePlace(data, along, some[0]);
  const names = some.map((at) => findLabel(data, along, at));
  const starts = some.flatMap((at, index) =>
    index > 0 && all.indexOf(at) === all.indexOf(some[index - 1]) + 1 ? [] : [index],
  );
  const parts = starts.flatMap((start, index) => {
    const part = names.slice(start, starts[index + 1]);
    if (part.length < 3) return part;
    return [say(data.words, "explore.from_to", { first: part[0], last: part[part.length - 1] })];
  });
  return say(data.words, "explore.rounds", { rounds: joinNames(parts) });
}

/** @param {string[]} names */
function joinNames(names) {
  return new Intl.ListFormat("en-GB").format(names);
}
