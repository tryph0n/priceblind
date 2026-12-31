/* What stands above a list of answers: the result in words, the chosen filters, and what to do when they keep nothing. */

import { ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { keepAllAnswers } from "../state/view.js";
import { nameFilters } from "./view-name.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/state.js").State} State */

/**
 * A phrase of the result, with the number that begins it in large figures.
 * @param {string} phrase
 */
export function drawPhrase(phrase) {
  const [number, ...rest] = phrase.split(" ");
  return [el("b", {}, number), ` ${rest.join(" ")} `];
}

/**
 * The chosen filters, and the length of the list when they pick some of the answers: the result above counts them all.
 * The rounds are not there, because the sentence on the questions names them.
 * @param {Data} data
 * @param {State} state
 * @param {{ listed: number, total: number }} numbers
 */
export function describeFilters(data, state, { listed, total }) {
  const { [ROUND]: _, ...filters } = state.filters;
  const named = nameFilters(data, { filters, all_questions: false });
  if (named.length === 0 || listed === 0) return [];
  const sentences = [say(data.words, "answers.filters", { filters: named.join("; ") })];
  if (listed < total) sentences.push(say(data.words, "answers.listed", { number: listed, total }));
  return [el("p", { class: "basis" }, sentences.join(" "))];
}

/**
 * A link can ask for an answer that its own list leaves out, for example after a later round that asked fewer questions.
 * @param {Data} data
 * @param {State} state
 */
export function drawMissed(data, state) {
  const link = drawLink(data, keepAllAnswers(state), "answers.show_missed");
  return el("p", { role: "alert" }, say(data.words, "answers.missed"), " ", link);
}

/**
 * The filters that empty the list, and the way out. The model and the round stay: the visitor chose them to read this list.
 * @param {Data} data
 * @param {State} state
 * @param {string} list the `id` of the list that comes back
 */
export function drawNothing(data, state, list) {
  const { words } = data;
  const named = nameFilters(data, { filters: state.filters, all_questions: false });
  const sentence = say(words, "answers.nothing", { filters: named.join("; ") });
  const link = drawLink(data, change(data, state, { filters: {} }), "answers.clear", { id: list });
  return el("p", { class: "nothing" }, sentence, " ", link);
}

/**
 * @param {Data} data
 * @param {State} state
 * @param {string} word
 * @param {{ id?: string }} [id]
 */
export function drawLink(data, state, word, id = {}) {
  return el("a", { ...id, href: write(data, state) }, say(data.words, word));
}
