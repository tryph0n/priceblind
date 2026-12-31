/* The lists of the column: rows and cells to tick or to choose, made of the native controls of the browser. */

import { el } from "./dom.js";

/**
 * A row or a cell. `note` holds the text at its end, and `sign` the drawing before the name of a row.
 * @typedef {{ node: HTMLElement, input: HTMLInputElement, note: HTMLElement }} Option
 */
/** @typedef {"checkbox" | "radio"} Type */

/**
 * A row: its whole width can be clicked.
 * @param {Type} type
 * @param {string} list the name of the list: one radio button at a time is on in it
 * @param {...(string | Node)} name
 * @returns {Option & { sign: HTMLElement }}
 */
export function makeRow(type, list, ...name) {
  const input = makeInput(type, list);
  const [sign, note] = [el("span", { class: "sign" }), el("span", { class: "note" })];
  return {
    node: el("label", { class: "row" }, input, sign, el("span", { class: "name" }, ...name), note),
    input,
    sign,
    note,
  };
}

/**
 * A cell of a strip of numbers. Only its number is seen, and a screen reader gets `name` in its place.
 * @param {Type} type
 * @param {string} list
 * @param {string} number
 * @returns {Option & { name: HTMLElement }}
 */
export function makeCell(type, list, number) {
  const input = makeInput(type, list);
  const [name, note] = [el("span", { class: "unseen" }), el("span", { class: "unseen" })];
  const seen = el("span", { "aria-hidden": "true" }, number);
  return {
    node: el("label", { class: "cell" }, input, name, " ", note, seen),
    input,
    name,
    note,
  };
}

/**
 * A list with its title, and a note at the end of the title.
 * @param {string | Node} title
 * @param {...Node} content
 */
export function makeGroup(title, ...content) {
  const note = el("span", { class: "note" });
  const legend = el("legend", {}, el("span", { class: "title" }, title, " ", note));
  return { node: el("fieldset", { class: "group" }, legend, ...content), note };
}

/**
 * @param {Type} type
 * @param {string} name
 */
function makeInput(type, name) {
  return /** @type {HTMLInputElement} */ (el("input", { type, name }));
}
