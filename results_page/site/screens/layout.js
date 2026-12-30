/* What Explore and Answers share: the column of the choices at the left, a sentence as long as the choice is not made,
 * then the result. On a phone, they follow in this order: the sentence, what must be chosen, the filters, the result.
 */

import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change, takeOtherSet } from "../state/change.js";
import { isChosen } from "../state/view.js";
import { buildFilters } from "./filters.js";
import { describeSize } from "./frame.js";
import { drawTab, prepareTab, sayQuestions } from "./tab-content.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */
/** @typedef {import("./choices.js").Column} Column */
/** @typedef {import("./choices.js").Part} Part */

/**
 * What makes a screen its own, before a choice. What comes after it is in tab-content.js: it draws all again at each
 * change, and an element with an `id` keeps the focus.
 * @typedef {object} Own
 * @property {State["tab"]} name
 * @property {string} title the word of its title
 * @property {(data: Data, state: State) => string[]} describeOpening what to choose, and what comes then. The lines after
 *   the first one follow the number of rounds
 * @property {(data: Data, column: Column) => Part} buildChoice the white part of the column
 */

/**
 * A screen with the column. Its elements are made once: the result alone is made again.
 * @param {Own} own
 * @returns {import("./frame.js").Screen}
 */
export function makeScreen(own) {
  /** @type {ReturnType<typeof build> | null} */
  let built = null;
  const draw = (/** @type {Opened} */ opened, /** @type {State} */ state, /** @type {Show} */ show) => {
    built ??= build(own, opened, show);
    built.update(state);
    return [built.node];
  };
  return { name: own.name, title: own.title, draw };
}

/**
 * @param {Own} own
 * @param {Opened} opened
 * @param {Show} show
 */
function build(own, opened, show) {
  const { data } = opened;
  /** @type {State | undefined} */
  let present;
  const status = el("p", { class: "unseen", role: "status" });
  const announce = (/** @type {string} */ text) => status.replaceChildren(text);
  /** @type {Column["choose"]} */
  const choose = (choice, describe) => {
    const before = /** @type {State} */ (present); // a click comes after the first drawing
    const next = change(data, before, choice);
    show(next);
    announce(describe(next, before));
  };
  const choice = own.buildChoice(data, { choose, announce });
  const filters = buildFilters(opened, own.name, { choose, announce });
  const intro = el("div", { class: "intro" });
  const result = el("div", { class: `result of-${own.name}` });
  const column = el("div", { class: "column" }, el("div", { class: "must" }, ...choice.nodes), ...filters.nodes);
  const updateResult = (/** @type {State} */ state) => {
    const isMade = isChosen(state);
    replaceResult(result, isMade ? drawTab(own.name, opened, state, show) : []);
    if (!isMade) prepareTab(own.name);
  };
  const update = (/** @type {State} */ state) => {
    const before = present;
    present = state;
    if (before && isSameView(data, before, state)) return updateResult(state);
    const isOtherSet = before && isSameView(data, takeOtherSet(data, before), state);
    status.replaceChildren();
    choice.update(state);
    filters.update(state);
    intro.replaceChildren(...(isChosen(state) ? [] : drawIntro(own, data, state)));
    updateResult(state);
    if (isOtherSet && isChosen(state)) announce(sayQuestions(own.name, opened, state));
  };
  return { node: el("div", { class: "choosing" }, intro, column, result, status), update };
}

/**
 * Do two states differ by the open answer alone? The column then has nothing new. An answer that the list lost closes by
 * itself, just after the choice that took it away, and must not empty what a screen reader is told of this choice.
 * @param {Data} data
 * @param {State} one
 * @param {State} other
 */
function isSameView(data, one, other) {
  return write(data, { ...one, answer: null }) === write(data, { ...other, answer: null });
}

/**
 * The page before the choice: what to choose and what comes then, and never an empty chart. The title is only for a
 * screen reader, because the tab says it already.
 * @param {Own} own
 * @param {Data} data
 * @param {State} state
 */
function drawIntro({ title, describeOpening }, data, state) {
  const [lead, ...notes] = describeOpening(data, state);
  return [
    el("h1", { class: "unseen" }, say(data.words, title)),
    el("p", { class: "lead" }, lead),
    el("p", { class: "count" }, [describeSize(data), ...notes].join(" ")),
  ];
}

/**
 * The new result in place of the old one. The element that has the focus gives it to the one with the same `id`.
 * @param {HTMLElement} result
 * @param {Node[]} nodes
 */
function replaceResult(result, nodes) {
  const focused = document.activeElement;
  const id = focused && result.contains(focused) ? focused.id : "";
  result.replaceChildren(...nodes);
  if (id && result.contains(document.getElementById(id))) document.getElementById(id)?.focus();
}
