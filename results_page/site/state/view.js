/* What the calculations read of the state: one view, made here for every screen, so that no two screens count apart. */

import { readFirst } from "../calc/sides.js";
import { listChosen, MODEL, SOURCE } from "../calc/view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("./state.js").State} State */
/** @typedef {import("../calc/view.js").View} View */

/**
 * Did the visitor choose what a result needs? A model or more in Explore, a model and a round in Answers.
 * @param {State} state
 */
export function isChosen({ tab, models, model, round }) {
  return tab === "explore" ? models.length > 0 : model !== null && round !== null;
}

/**
 * The view that a state asks for. Before the choice, it has all the questions of all the models, for the numbers beside
 * the filters: the filters on the answers wait, because there is no answer to pick yet.
 * @param {Data} data
 * @param {State} state
 * @returns {View}
 */
export function makeView(data, state) {
  const { tab, measure, along, split_by, all_questions, filters } = state;
  const ways = { measure, along, split_by };
  if (!isChosen(state)) return { ...ways, all_questions: true, filters: dropAnswerFilters(data, filters) };
  const models = tab === "explore" ? state.models : [String(state.model)];
  const { round, series } = state;
  return { ...ways, all_questions, round, series, filters: { ...filters, [MODEL]: models } };
}

/**
 * The view of the numbers beside the filters. A comparison lists all the questions of its first side, read with the
 * grades that the two sides share: a number there is then the number of rows that a click gives.
 * @param {Opened} opened
 * @param {State} state
 * @returns {View}
 */
export function makeCountedView(opened, state) {
  const view = makeView(opened.data, state);
  const { model, round, against, filters } = state;
  if (model === null || round === null || against === null) return view;
  const { source, series } = readFirst(opened, { model, round }, against, filters);
  const kept = source === null ? view.filters : { ...view.filters, [SOURCE]: [source] };
  return { ...view, all_questions: true, series, filters: kept };
}

/**
 * The filters that change which questions are counted, without those that pick some of the answers. A chart takes no
 * other, nor does the sentence on the set of questions.
 * @param {Data} data
 * @param {View["filters"]} filters
 * @returns {View["filters"]}
 */
export function dropAnswerFilters(data, filters) {
  const picking = new Set(listChosen(data, filters, "answer").map(({ key }) => key));
  return Object.fromEntries(Object.entries(filters).filter(([key]) => !picking.has(key)));
}

/**
 * The state whose list has every answer of the model in the round. Only the source of the grades stays: it says whose
 * grades to read, and leaves no answer out.
 * @param {State} state
 * @returns {State}
 */
export function keepAllAnswers(state) {
  const filters = Object.fromEntries(Object.entries(state.filters).filter(([key]) => key === SOURCE));
  return { ...state, series: null, all_questions: true, filters };
}
