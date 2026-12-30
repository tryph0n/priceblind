/* The numbers of the column of filters. Each one is the length of a list of the visitor. */

import { countRows } from "../calc/compare.js";
import { countQuestions, countValues } from "../calc/list.js";
import { makeView } from "./view.js";

/** @typedef {import("../calc/view.js").View} View */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./state.js").State} State */

/**
 * How many questions the present choices keep.
 * @param {Opened} opened
 * @param {State} state
 */
export function countListed(opened, state) {
  return findCounter(state)(opened, makeView(opened.data, state));
}

/**
 * How many questions there are with each value of a filter alone. A click on a second value adds its questions to those of
 * the first one.
 * @param {Opened} opened
 * @param {State} state
 * @param {string} key of the filter
 */
export function countEachValue(opened, state, key) {
  return countValues(opened, makeView(opened.data, state), key, findCounter(state));
}

/**
 * A comparison has rows that its first side alone does not have, and reads the grades and the series that both sides
 * share. So its rows are counted, and not the questions of the first side.
 * @param {State} state
 * @returns {(opened: Opened, view: View) => number}
 */
function findCounter({ model, round, against }) {
  if (model === null || round === null || against === null) return countQuestions;
  return (opened, { filters }) => countRows(opened, { first: { model, round }, against, filters });
}
