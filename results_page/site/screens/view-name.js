/* The title of the window. It names the view, so that a visitor can tell two windows apart, and two steps of Back. */

import { findFilter, findLabel, findMeasure, findWay, MODEL, ROUND } from "../calc/view.js";
import { joinWords, say } from "../parts/words.js";
import { namePlace } from "./rounds.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/state.js").State} State */

/**
 * The choices of a tab, then its name: a narrow window shows only the first words. A tab with nothing chosen gives its
 * name alone. Each choice that gives a step of Back has its words here.
 * @param {Data} data
 * @param {State} state
 * @param {string} title the word of the name of the tab
 */
export function describeView(data, state, title) {
  return [...nameChoices(data, state), say(data.words, title)].join(", ");
}

/**
 * The choices alone, each in its words.
 * @param {Data} data
 * @param {State} state
 */
export function nameChoices(data, state) {
  return { explore: nameChart, answers: nameList, data: () => [] }[state.tab](data, state);
}

/**
 * @param {Data} data
 * @param {State} state
 */
function nameChart(data, state) {
  const { measure, along, split_by, models, point } = state;
  const isUsual = measure === data.measures[0].key && along === data.along[0].filter;
  const names = models.map((model) => findLabel(data, MODEL, model));
  const way = findWay(data.along, along);
  const place = point ? namePlace(data, along, point.at) : "";
  return [
    ...names,
    ...(names.length > 0 || !isUsual ? [`${findMeasure(data, measure).label} ${way}`] : []),
    ...(point ? [say(data.words, "explore.shown", { name: findLabel(data, split_by, point.line), place })] : []),
    ...(split_by === data.split_by[0].filter ? [] : [nameEach(data, state)]),
    ...nameFilters(data, state),
  ];
}

/**
 * The title of a chart, or of the table of its numbers: "Right answers over the rounds, one line for each model".
 * @param {Data} data
 * @param {State} state
 */
export function titleChart(data, state) {
  const { label } = findMeasure(data, state.measure);
  return `${label} ${findWay(data.along, state.along)}, ${nameEach(data, state)}`;
}

/**
 * How the title of a chart ends: "one line for each shop".
 * @param {Data} data
 * @param {Pick<State, "along" | "split_by">} state
 */
function nameEach(data, { along, split_by }) {
  return `${say(data.words, `choices.each_${along}`)} ${findWay(data.split_by, split_by)}`;
}

/**
 * @param {Data} data
 * @param {State} state
 */
function nameList(data, state) {
  const { model, round, against, answer } = state;
  return [
    ...(answer === null ? [] : [nameAnswer(data, state, answer)]),
    ...(model === null ? [] : [findLabel(data, MODEL, model)]),
    ...(round === null ? [] : [say(data.words, "choices.round_number", { number: findLabel(data, ROUND, round) })]),
    ...(against === null ? [] : [say(data.words, "choices.against", { side: nameSide(data, against) })]),
    ...nameFilters(data, state),
  ];
}

/**
 * The open answer. In a comparison, both sides have one for the same question.
 * @param {Data} data
 * @param {Pick<State, "against">} state
 * @param {NonNullable<State["answer"]>} answer
 */
function nameAnswer(data, { against }, { question_id: question, is_against }) {
  if (against === null || !is_against) return say(data.words, "answer.question", { question });
  return say(data.words, "answer.question_of", { question, side: nameSide(data, against) });
}

/**
 * A model in a round: "model A, round 8".
 * @param {Data} data
 * @param {import("../calc/sides.js").Side} side
 */
export function nameSide(data, { model, round }) {
  const names = { model: findLabel(data, MODEL, model), round: findLabel(data, ROUND, round) };
  return say(data.words, "choices.side", names);
}

/**
 * "Shop: Garden shop and Bike shop", for each filter.
 * @param {Data} data
 * @param {Pick<State, "filters" | "all_questions">} state
 */
export function nameFilters(data, { filters, all_questions }) {
  const named = Object.entries(filters).map(([key, values]) => {
    const names = values.map((value) => findLabel(data, key, value));
    return `${findFilter(data, key).label}: ${joinWords(names)}`;
  });
  return all_questions ? [...named, say(data.words, "choices.all_questions")] : named;
}
