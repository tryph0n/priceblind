/* The column: what a visitor must choose. Models to tick in Explore. */

import { findFilter, MODEL, ROUND } from "../calc/view.js";
import { breakAfterSlashes, el } from "../parts/dom.js";
import { drawMark } from "../parts/marks.js";
import { makeGroup, makeRow } from "../parts/options.js";
import { say } from "../parts/words.js";
import { listShown } from "../state/lines.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/state.js").State} State */

/**
 * What a part of the column calls. `choose` shows the page with another choice, then tells it to a screen reader: the
 * words come from the state that this choice gave, and from the one of before. `announce` only tells.
 * @typedef {object} Column
 * @property {(choice: Partial<State>, describe: (next: State, before: State) => string) => void} choose
 * @property {(text: string) => void} announce
 */
/**
 * A part of the column. It stays in the page from one choice to the next, so that the focus does not move: `update`
 * brings it up to date.
 * @typedef {{ nodes: Node[], update: (state: State) => void }} Part
 */

/**
 * The models of Explore, a few at most. Above that number, a model that is not ticked is locked: a visitor of the
 * keyboard still reaches it, and gets the reason.
 * @param {Data} data
 * @param {Column} column
 * @returns {Part}
 */
export function buildTicks(data, { choose, announce }) {
  const { words, limits } = data;
  const most = limits.most_lines;
  /** @type {string[]} */
  let ticked = [];
  const list = buildModels(data, "checkbox", say(words, "choices.models"), ({ key, label, input }) => {
    const models = input.checked ? [...ticked, key] : ticked.filter((one) => one !== key);
    const word = input.checked ? "choices.added" : "choices.removed";
    choose({ models }, (next) => say(words, word, { name: label, left: describeTicked(data, next) }));
  });
  const why = el("p", { class: "why", id: "most-models" }, say(words, "choices.locked", { most }));
  list.node.append(why);
  if (list.options.length > most) list.note.append(say(words, "choices.most", { most }));
  for (const { input } of list.options) {
    input.addEventListener("click", (event) => {
      if (input.getAttribute("aria-disabled") !== "true") return;
      event.preventDefault();
      announce(say(words, "choices.locked", { most }));
    });
  }
  const update = (/** @type {State} */ { models, marks, split_by }) => {
    ticked = models;
    const isFull = models.length >= most;
    list.update(models);
    why.hidden = !isFull || list.options.length <= most;
    for (const { key, input, sign } of list.options) {
      const hasMark = models.includes(key) && split_by === MODEL;
      sign.replaceChildren(...(hasMark ? [drawMark(marks[key])] : []));
      setLock(input, isFull && !models.includes(key), why.id);
    }
  };
  return { nodes: [list.node], update };
}

/**
 * The list of the models, with the number of rounds beside each one. On a phone, its title folds it to the chosen ones.
 * @param {Data} data
 * @param {import("../parts/options.js").Type} type
 * @param {string} title
 * @param {(option: { key: string, label: string, input: HTMLInputElement }) => void} pick
 */
function buildModels(data, type, title, pick) {
  const options = findFilter(data, MODEL).values.map(({ key, label }) => {
    const option = { key, label, ...makeRow(type, `${type}-model`, ...breakAfterSlashes(label)) };
    option.note.textContent = countRounds(data, listAsked(data, key).length);
    option.input.addEventListener("change", () => pick(option));
    return option;
  });
  const button = el("button", { type: "button", class: "fold" }, title);
  const head = el("h2", {}, el("span", { class: "still" }, title), button);
  const { node, note } = makeGroup(head, ...options.map((option) => option.node));
  const fold = (/** @type {boolean} */ isFolded) => {
    node.classList.toggle("is-folded", isFolded);
    button.setAttribute("aria-expanded", String(!isFolded));
  };
  button.addEventListener("click", () => fold(!node.classList.contains("is-folded")));
  fold(false);
  const update = (/** @type {string[]} */ chosen) => {
    for (const { key, input } of options) input.checked = chosen.includes(key);
    if (chosen.length === 0) fold(false); // a folded list shows the chosen ones, and there is none
  };
  return { node, note, options, update };
}

/**
 * @param {HTMLInputElement} input
 * @param {boolean} isLocked
 * @param {string} why the id of the reason
 */
function setLock(input, isLocked, why) {
  if (isLocked) {
    input.setAttribute("aria-disabled", "true");
    input.setAttribute("aria-describedby", why);
  } else {
    input.removeAttribute("aria-disabled");
    input.removeAttribute("aria-describedby");
  }
}

/**
 * The rounds that asked a model.
 * @param {Data} data
 * @param {string} model
 */
function listAsked(data, model) {
  return listShown(data, { models: [model], filters: {} }, ROUND);
}

/**
 * "2 models, 8 rounds", or that nothing is ticked.
 * @param {Data} data
 * @param {State} state
 */
function describeTicked(data, state) {
  const number = state.models.length;
  if (number === 0) return say(data.words, "choices.no_model");
  const models = number === 1 ? say(data.words, "frame.one_model") : say(data.words, "frame.models", { number });
  const rounds = countRounds(data, listShown(data, state, ROUND).length);
  return say(data.words, "choices.ticked", { models, rounds });
}

/**
 * @param {Data} data
 * @param {number} number
 */
function countRounds({ words }, number) {
  return number === 1 ? say(words, "choices.one_round") : say(words, "choices.rounds", { number });
}
