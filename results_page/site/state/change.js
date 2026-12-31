/* What a choice does to the state. No function changes a state in place: it takes one and gives a new one. */

import { MODEL, ROUND } from "../calc/view.js";
import { countSeries, settle } from "./settle.js";
import { listChartFilters, NOT_READING } from "./state.js";

/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("./state.js").State} State */
/** @typedef {import("./state.js").Tab} Tab */
/** @typedef {{ line?: string, round?: string | null, series?: number | null, filters?: State["filters"] }} Figure */

/** The words that are an error after any choice. The names that the choice gives itself are one too. */
const UNKNOWN = ["tab", "measure", "way", "model", "round", "value"];

/**
 * The state after a choice, for example `change(data, state, { model })`. What no longer goes with it leaves: a round
 * that the new model was not asked, a point of a line that is gone, the mark of this line, an answer of another round.
 *
 * A filter that a figure of the chart set is the visitor's own once they choose other values for it, or none: it then
 * stays with the return to the chart.
 *
 * A choice that names what the data do not have is an error, because the page would else show another view than the one
 * that was asked. `null` ends a choice, and is never an error.
 * @param {Data} data
 * @param {State} state
 * @param {Partial<State>} choice
 * @returns {State}
 */
export function change(data, state, choice) {
  const wanted = { ...state, ...choice };
  // The number of series comes with a figure, and holds only for the questions of this figure.
  const { model, round, series, filters } = choice;
  if (series === undefined && [model, round, filters].some((one) => one !== undefined)) wanted.series = null;
  if (filters && !choice.chart_filters) {
    const isKept = (/** @type {string} */ key) => isSame(state.filters[key], filters[key]);
    const kept = Object.entries(state.chart_filters).filter(([key]) => isKept(key));
    wanted.chart_filters = Object.fromEntries(kept);
  }
  const { state: next, problems } = settle(data, wanted);
  const unknown = problems.find(({ word }) => UNKNOWN.includes(word) || Object.hasOwn(choice, word));
  if (unknown) throw new Error(`A choice names a ${unknown.word} that is not in the data: ${JSON.stringify(choice)}`);
  return next;
}

/**
 * The state that the link to the other set of questions gives.
 * @param {Data} data
 * @param {State} state
 */
export function takeOtherSet(data, state) {
  return change(data, state, { all_questions: !state.all_questions });
}

/**
 * Do two choices of one filter have the same values, in any order?
 * @param {string[]} [one]
 * @param {string[]} [other]
 */
function isSame(one = [], other = []) {
  return one.length === other.length && one.every((value) => other.includes(value));
}

/**
 * The state of another tab, with the choices that go with it.
 * @param {Data} data
 * @param {State} state
 * @param {Tab} tab
 */
export function goToTab(data, state, tab) {
  if (tab === "explore") return openExplore(data, state);
  // From Data, Answers comes back as it was.
  if (tab === "answers" && !state.model && !state.round) return openAnswers(data, state);
  return change(data, state, { tab });
}

/**
 * The chart, from any tab: with the ticked models when the one that was read is there, else with this one alone. The
 * filters that its figure set leave, so that all its lines are there again, and those that the visitor chose stay.
 * @param {Data} data
 * @param {State} state
 */
function openExplore(data, state) {
  const { model, models } = state;
  return change(data, state, {
    tab: "explore",
    models: model === null || models.includes(model) ? models : [model],
    filters: listChartFilters(state),
    chart_filters: NOT_READING.chart_filters,
  });
}

/**
 * The answers behind the chosen point: its model and its round. A shop or a kind of question becomes a filter, so that
 * the list holds the questions of this point and no other. Without a point: the one ticked model, and no round.
 *
 * A figure gives what it was counted with, so that the list has the same number of questions: `round`, for a chart that
 * shows one round only; `series`; and `filters`, such as the source of the grades, or the fault of a count of faults.
 * For another point than the chosen one, give the state with this point in it. For a figure of a whole line, give the
 * state without a point, and the `line`.
 * @param {Data} data
 * @param {State} state
 * @param {Figure} [figure]
 */
export function openAnswers(data, state, { line, round = null, series = null, filters = {} } = {}) {
  const { point, along, split_by, models } = state;
  /** @type {Map<string, string>} */
  const chosen = new Map();
  if (point) chosen.set(split_by, point.line).set(along, point.at);
  else if (line !== undefined) chosen.set(split_by, line);
  const model = chosen.get(MODEL) ?? (models.length === 1 ? models[0] : null);
  const ofRound = chosen.get(ROUND) ?? round;
  chosen.delete(MODEL);
  chosen.delete(ROUND);
  // A chart takes this number from its graded rounds. A round without a grade can have fewer series, and needs no number.
  const isAsked = series !== null && series <= countSeries(data, { model, round: ofRound });
  const ofPoint = Object.fromEntries([...chosen].map(([key, value]) => [key, [value]]));
  const onChart = listChartFilters(state);
  const ofFigure = { ...filters, ...ofPoint };
  return change(data, state, {
    tab: "answers",
    model,
    round: ofRound,
    series: isAsked ? series : null,
    filters: { ...onChart, ...ofFigure },
    chart_filters: Object.fromEntries(Object.keys(ofFigure).map((key) => [key, onChart[key] ?? []])),
  });
}
