/* One filter of the column: its list, the numbers beside its values, and what a click on one gives. */

import { EFFORT, ROUND } from "../calc/view.js";
import { breakAfterSlashes, el } from "../parts/dom.js";
import { drawMark, drawResultMark } from "../parts/marks.js";
import { makeGroup, makeRow } from "../parts/options.js";
import { say } from "../parts/words.js";
import { findDay, makeStrip } from "./rounds.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Filter} Filter */
/**
 * @typedef {import("../parts/options.js").Option & {
 *   key: string, label: string, number?: number, sign?: HTMLElement, isOnly?: boolean,
 * }} Value
 */

/**
 * `picksAnswers`: it keeps some of the answers, and does not change which questions are asked. `update` ticks the chosen
 * values, and `showNumbers` puts the number of questions beside each one. In a comparison, `nameSide` says whose answers
 * the filter picks. null: there is one side only.
 * @typedef {object} Group
 * @property {string} key
 * @property {string} label
 * @property {boolean} isMore
 * @property {boolean} picksAnswers
 * @property {HTMLElement} node
 * @property {(chosen: string[]) => void} update
 * @property {(numbers: Record<string, number>) => void} showNumbers
 * @property {(marks: Record<string, number>) => void} showMarks puts the mark of its line beside each value that has one
 * @property {(side: string | null) => void} nameSide
 * @property {(models: string[]) => void} [nameRepeats] of the strip of the rounds
 */
/**
 * What a click calls, with all the values that are then chosen, and with the words for a screen reader.
 * @typedef {(key: string, chosen: string[], said: string) => void} Pick
 */

/**
 * @param {Data} data
 * @param {Filter} filter
 * @param {Pick} pick
 * @returns {Group}
 */
export function buildFilter(data, filter, pick) {
  const { key, label, is_more: isMore, meaning, reads, values } = filter;
  const { words } = data;
  const { nodes, list, usual, nameRepeats } = buildValues(data, filter);
  const title = el("span", {}, label);
  const said = meaning === null ? [] : [el("p", { class: "only" }, meaning)];
  const { node, note } = makeGroup(title, ...said, ...nodes);
  const picksAnswers = reads === "answer";
  /** @type {string[]} */
  let present = [];
  for (const { input, ...value } of list) {
    input.addEventListener("change", () => {
      const others = usual ? [] : present.filter((one) => one !== value.key);
      const word = input.checked ? "choices.on" : "choices.off";
      pick(key, input.checked ? [...others, value.key] : others, say(words, word, { value: value.label }));
    });
    input.addEventListener("blur", () => list.forEach(showNumber));
  }
  usual?.input.addEventListener("change", () => pick(key, [], say(words, "choices.on", { value: usual.label })));

  const update = (/** @type {string[]} */ chosen) => {
    present = chosen;
    if (usual) usual.input.checked = chosen.length === 0;
    else if (list.some(({ isOnly }) => !isOnly)) note.textContent = countChosen(data, chosen.length, values.length);
    for (const value of list) {
      value.input.checked = chosen.includes(value.key);
      showNumber(value);
    }
  };
  const showNumbers = (/** @type {Record<string, number>} */ numbers) => {
    for (const value of list) {
      value.number = numbers[value.key];
      showNumber(value);
    }
  };
  const showMarks = (/** @type {Record<string, number>} */ marks) => {
    for (const value of list) value.sign?.replaceChildren(...(value.key in marks ? [drawMark(marks[value.key])] : []));
  };
  const nameSide = (/** @type {string | null} */ side) => {
    title.textContent = side === null || !picksAnswers ? label : say(words, "choices.of_side", { filter: label, side });
  };
  return { key, label, isMore, picksAnswers, node, update, showNumbers, showMarks, nameSide, nameRepeats };
}

/**
 * The values of a filter. The rounds are a strip of numbers, and one round alone is a sentence. One effort alone is one
 * too, which the filter has as its meaning: `isOnly` is its row. The grades of a list come from one source, so that filter
 * has radio buttons, and `usual` is the one of the source that the page chooses.
 * @param {Data} data
 * @param {Filter} filter
 * @returns {{ nodes: Node[], list: Value[], usual?: Value, nameRepeats?: Group["nameRepeats"] }}
 */
function buildValues(data, { key, reads, values }) {
  const { words } = data;
  if (key === ROUND) {
    if (values.length === 1) {
      const day = findDay(data, values[0].key);
      return { nodes: [el("p", { class: "only" }, say(words, "choices.only_round", { day }))], list: [] };
    }
    const { nodes, cells, nameRepeats } = makeStrip(data, "checkbox", key);
    return { nodes, list: cells, nameRepeats };
  }
  const isOne = reads === "grade";
  const list = values.map((value) => {
    const row = makeRow(isOne ? "radio" : "checkbox", key, ...breakAfterSlashes(value.label));
    row.sign.append(...drawResultMarks(key, value.key));
    return { ...value, ...row, isOnly: key === EFFORT && values.length === 1 };
  });
  if (!isOne) return { nodes: list.map(({ node }) => node), list };
  const label = say(words, "choices.usual_source");
  const usual = { key: "", label, ...makeRow("radio", key, label) };
  usual.node.classList.add("is-usual");
  return { nodes: [usual, ...list].map(({ node }) => node), list, usual };
}

/**
 * The result marks of a value, as those of the answers that it keeps. An answer that is full but cut has no false
 * statement, so this value has two.
 * @param {string} key of the filter
 * @param {string} value
 */
function drawResultMarks(key, value) {
  if (key === "fault") return [drawResultMark("wrong", true)];
  if (key !== "result") return [];
  const result = /** @type {Parameters<typeof drawResultMark>[0]} */ (value);
  return [drawResultMark(result), ...(value === "flawed" ? [drawResultMark(result, true)] : [])];
}

/**
 * The number of a value. A value with no question has no box, because it gives an empty list. It keeps the box as long
 * as it is ticked, to untick it, or has the focus, which has nowhere to go. A value that is the only one has a row in
 * these two cases alone: an address can tick it.
 * @param {Value} value
 */
function showNumber({ node, input, note, number, isOnly = false }) {
  const isInUse = input.checked || input === document.activeElement;
  const isNone = number === 0 && !isInUse;
  node.hidden = isOnly && !isInUse;
  note.textContent = number === undefined ? "" : String(number);
  node.classList.toggle("is-none", isNone);
  input.disabled = isNone;
}

/**
 * @param {Data} data
 * @param {number} number
 * @param {number} total
 */
function countChosen({ words }, number, total) {
  return number === 0 ? say(words, "choices.all") : say(words, "choices.some", { number, total });
}
