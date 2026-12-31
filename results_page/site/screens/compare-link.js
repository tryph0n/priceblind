/* The way in to a comparison from a list of answers. The one from the point of the chart is in its box. */

import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { findOther } from "../state/other-side.js";
import { compareWith } from "../state/sides.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

/**
 * The link of a list to the comparison, whose title then holds the lists of the sides. When there is no other side, a
 * sentence says what is needed.
 * @param {Opened} opened
 * @param {State} state that of Answers, with its model and its round
 */
export function drawOpening(opened, state) {
  const { data } = opened;
  const other = findOther(opened, { model: String(state.model), round: String(state.round) }, state.filters);
  if (other === null) return el("span", { class: "quiet" }, say(data.words, "comparison.none_to_open"));
  const href = write(data, compareWith(data, state, other));
  return el("a", { id: "compare", href }, say(data.words, "comparison.open"));
}
