/* The box under the chart: one point in words, a list for its line and two arrows for its place. It gives with the
 * keyboard, and without the drawing, each figure that the chart shows.
 */

import { readEffort } from "../calc/efforts.js";
import { isShare, writeFigure, writeRange } from "../calc/figure.js";
import { findPoint } from "../calc/points.js";
import { findRepeated } from "../calc/repeats.js";
import { findLabel, findMeasure, isRepeat, KIND, MODEL, ROUND } from "../calc/view.js";
import { openRuns } from "../data/opened.js";
import { breakAfterSlashes, el } from "../parts/dom.js";
import { drawMark } from "../parts/marks.js";
import { drawPickList } from "../parts/pick-list.js";
import { nameQuestions } from "../parts/question-set.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { openPoint } from "../state/chart.js";
import { compareWith, listSides } from "../state/sides.js";
import { nameReason, warnOfFewerTries } from "./chart-notes.js";
import { describeEffort, nameEffortChange } from "./effort.js";
import { findDay, namePlace, sayRepeat } from "./rounds.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/chart.js").LineChange} LineChange */
/** @typedef {import("../state/state.js").State} State */

const SAID = "point-said"; // the id of the sentences, which each control reads after it moves the point

/**
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 * @param {LineChange[]} changes
 * @param {import("../state/store.js").Show} show
 */
export function drawPoint(opened, state, chartView, changes, show) {
  const { data } = opened;
  const { words } = data;
  const { shown } = chartView;
  const choose = (/** @type {Partial<typeof shown>} */ part) =>
    show(change(data, state, { point: { ...shown, ...part } }));
  const { figure, count, more, see } = describePoint(data, state, chartView, changes);
  const answers = openPoint(opened, state, chartView, shown);
  const href = write(data, answers);
  return el(
    "section",
    { class: state.point ? "point is-chosen" : "point", "aria-label": say(words, "explore.point") },
    el("p", { class: figure === null ? "figure is-none" : "figure" }, figure ?? say(words, "explore.no_figure")),
    el(
      "div",
      { class: "of" },
      ...drawLines(data, state, chartView, choose),
      ...drawPlaces(data, state, chartView, choose),
    ),
    el("p", { class: "said", id: SAID }, ...(count === null ? [] : [el("b", {}, count), " "]), more.join(" ")),
    el(
      "div",
      { class: "actions" },
      ...(see === null ? [] : [el("a", { class: "action", id: "see-answers", href }, see)]),
      ...(see === null || state.along !== ROUND
        ? []
        : drawRoundOpening(data, answers, findChange(shown, changes)?.since)),
    ),
  );
}

/**
 * "Compare with round 7", for a point of the chart: the round before that has its line, or the one that a repeat asks
 * again. Nothing for the first one.
 * @param {Data} data
 * @param {State} state that of the answers of the point
 * @param {string | undefined} before the round before
 */
function drawRoundOpening(data, state, before) {
  const { model, round } = state;
  if (model === null || round === null) return [];
  const since = isRepeat(data, round) ? findRepeated(data, round, model) : before;
  if (!since) return [];
  const canCompare = listSides(data, { model, round }).some((side) => {
    return side.model === model && side.round === since && side.why === null;
  });
  if (!canCompare) return [];
  const href = write(data, compareWith(data, state, { model, round: since }));
  const name = say(data.words, "comparison.open_round", { round: findLabel(data, ROUND, since) });
  return [el("a", { class: "action", id: "compare-rounds", href }, name)];
}

/**
 * The words of the shown point: its figure, its count, what else a reader needs, and those of the link to its answers.
 * Without a figure, they say why.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {LineChange[]} changes
 * @returns {{ figure: string | null, count: string | null, more: string[], see: string | null }}
 */
export function describePoint(data, state, chartView, changes) {
  const { words, limits } = data;
  const { gaps, shown } = chartView;
  const measure = findMeasure(data, state.measure);
  const gap = gaps.find(({ line, at }) => line === shown.line && at === shown.at);
  const places = namePlace(data, state.along, shown.at);
  const holes = gap && say(words, "explore.hole", { places, why: nameReason(data, state, gap.why) });
  const isKind = state.along === KIND;
  const why = holes ? [say(words, "explore.gap", { holes })] : [];
  const changed = describeChange(data, state, shown, changes);
  const isRound = state.along === ROUND;
  const asked = isRound ? [say(words, "explore.asked_on", { day: findDay(data, shown.at) })] : [];
  const models = state.split_by === MODEL ? [shown.line] : state.models;
  const effort = isRound && models.length === 1 ? describeOwnEffort(data, shown, models[0], changes) : [];
  const repeat = isRound ? sayRepeat(data, shown.at, models) : [];
  const point = findPoint(chartView.chart, shown);
  const see = point ? nameList(data, measure, point) : null;
  if (!point || point.value === null)
    return { figure: null, count: null, more: [...why, ...effort, ...repeat, ...changed], see };
  return {
    figure: writeFigure(measure, limits, point),
    count: countPoint(data, measure, point),
    more: [
      ...(isKind && point.total < limits.few ? [say(words, "explore.few_of_kind")] : []),
      ...describeRest(data, measure, point),
      ...(isKind ? [] : why), // the table has a figure for each kind, also of a few questions
      ...asked,
      ...effort,
      ...repeat,
      ...(isRound ? warnOfFewerTries(data, state.measure, shown.at, models, chartView.chart.series) : []),
      ...changed,
    ],
    see,
  };
}

/**
 * The words of the link to the list of the point, which has one line for each question. An amount can come from several
 * answers to a question: the link then counts the questions.
 * @param {Data} data
 * @param {import("../data/load.js").Measure} measure
 * @param {import("../calc/points.js").Point} point
 */
function nameList({ words }, measure, { questions, answers, total }) {
  if (questions === 0) return null;
  const isRepeated = !isShare(measure) && Number(answers) > total;
  const what = `${isRepeated ? "question" : "answer"}${questions === 1 ? "" : "s"}`;
  return say(words, `explore.see_${what}`, { number: questions });
}

/**
 * @param {Data} data
 * @param {import("../data/load.js").Measure} measure
 * @param {import("../calc/points.js").Point} point
 */
function countPoint({ words }, measure, { seen, total, answers }) {
  if (!isShare(measure)) {
    const given = answers === 1 ? "explore.one_answer" : "explore.answers";
    const values = { answers: say(words, given, { number: Number(answers) }), questions: nameQuestions(words, total) };
    return say(words, "explore.measured", values);
  }
  return say(words, `explore.seen_${measure.key}`, { seen: Number(seen), total });
}

/**
 * The range of a share, what a person read of it, and the questions that are not in the figure.
 * @param {Data} data
 * @param {import("../data/load.js").Measure} measure
 * @param {import("../calc/points.js").Point} point
 */
function describeRest({ words }, measure, point) {
  const { persons, total, left_out } = point;
  const range = writeRange(measure, point);
  const left = isShare(measure) ? "explore.left_out" : "explore.left_out_amount";
  return [
    ...(range ? [say(words, "explore.range", range)] : []),
    ...(persons ? [say(words, "basis.read_questions", { persons, total })] : []),
    ...(left_out > 0 ? [say(words, left, { number: left_out })] : []),
  ];
}

/**
 * What changed for the line of the point since the round before: the words, then the questions. Nothing for its first.
 * @param {Data} data
 * @param {State} state
 * @param {import("../state/chart.js").Place} shown
 * @param {LineChange[]} changes
 */
function describeChange(data, { along }, shown, changes) {
  const { words } = data;
  const found = findChange(shown, changes);
  if (!found) return [];
  const { changed, added, removed } = found.questions;
  const parts = [
    ...found.words.map((word) => say(words, `explore.change_${word}`)),
    ...(changed.length === 1 ? [say(words, "explore.changed_1")] : []),
    ...(changed.length > 1 ? [say(words, "explore.changed_n", { number: changed.length })] : []),
    ...(added.length > 0 ? [say(words, "explore.added_n", { number: added.length })] : []),
    ...(removed.length > 0 ? [say(words, "explore.removed_n", { number: removed.length })] : []),
  ];
  const place = namePlace(data, along, found.since);
  if (found.effort) {
    const effort = nameEffortChange(data, found.effort);
    const others =
      parts.length === 0
        ? say(words, "explore.since_effort_only")
        : say(words, "explore.since_effort_too", { changes: parts.join(", ") });
    return [say(words, "explore.since_effort", { place, effort }), others];
  }
  if (parts.length === 0) return [say(words, "explore.since_nothing", { place })];
  return [say(words, "explore.since", { place, changes: parts.join(", ") })];
}

/**
 * The effort of the model in the round of the point, when the sentence on what changed does not give it already. Nothing
 * for a round that did not ask the model.
 * @param {Data} data
 * @param {ChartView["shown"]} shown
 * @param {string} model
 * @param {LineChange[]} changes
 */
function describeOwnEffort(data, shown, model, changes) {
  const isAsked = openRuns(data).some((run) => run.model_id === model && run.round === shown.at);
  if (!isAsked || findChange(shown, changes)?.effort) return [];
  return describeEffort(data, readEffort(data, model, shown.at));
}

/**
 * @param {ChartView["shown"]} shown
 * @param {LineChange[]} changes
 */
function findChange({ line, at }, changes) {
  return changes.find((one) => one.line === line && one.at === at);
}

/**
 * The line of the point, with its mark: a list when there are several.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {(part: { line: string }) => void} choose
 */
function drawLines(data, { split_by, marks }, { lines, shown }, choose) {
  const name = (/** @type {string} */ line) => findLabel(data, split_by, line);
  const mark = drawMark(marks[shown.line]);
  if (lines.length === 1)
    return [el("p", { class: "line" }, mark, el("span", {}, ...breakAfterSlashes(name(shown.line))))];
  const options = lines.map((line) => ({ value: line, name: name(line) }));
  const label = say(data.words, "explore.line_of");
  const { node, list } = drawPickList("point-line", label, options, shown.line, (line) => choose({ line }));
  list.setAttribute("aria-describedby", SAID);
  return [el("div", { class: "line" }, mark, node)];
}

/**
 * The place of the point between two arrows. An arrow with nothing after it stays, so that it keeps the focus.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {(part: { at: string }) => void} choose
 */
function drawPlaces(data, { along }, { places, shown }, choose) {
  const { words } = data;
  const place = namePlace(data, along, shown.at);
  const here = el("span", { class: "at" }, place);
  if (places.length === 1) return [here];
  const index = places.indexOf(shown.at);
  const drawArrow = (/** @type {"before" | "after"} */ side, /** @type {string | undefined} */ at) => {
    const label = say(words, `explore.${side}`, { place });
    const arrow = el("button", { type: "button", id: `point-${side}`, "aria-label": label, "aria-describedby": SAID });
    if (at === undefined) arrow.setAttribute("aria-disabled", "true");
    else arrow.addEventListener("click", () => choose({ at }));
    return arrow;
  };
  return [
    el("div", { class: "steps" }, drawArrow("before", places[index - 1]), here, drawArrow("after", places[index + 1])),
  ];
}
