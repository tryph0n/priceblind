/* A doubt, and the remarks of the person on the answer or on the question. They are drawn once, when an answer opens: a
 * field drawn again under the fingers of the person would lose its caret, its undo and a letter that is being composed.
 */

import { isMarked } from "../calc/grade.js";
import { byId, el } from "../parts/dom.js";
import { makeRow } from "../parts/options.js";
import { REMARKS } from "./grade-form-words.js";

/** @typedef {import("../calc/grade.js").Grade} Grade */

const FIELDS = /** @type {const} */ (["remark", "question"]);

/**
 * @param {Grade} grade
 * @param {import("./grade-form.js").Gestures} gestures
 */
export function drawRemarks(grade, { note }) {
  const doubt = makeRow("checkbox", "doubt", REMARKS.doubt);
  doubt.input.id = "doubt";
  doubt.input.addEventListener("change", () => note({ hasDoubt: doubt.input.checked }));
  const fields = FIELDS.map((name) => {
    const field = /** @type {HTMLTextAreaElement} */ (el("textarea", { id: name, rows: "2" }));
    // Not "change", which waits for the person to leave the field: they can close the page before.
    field.addEventListener("input", () => note({ [name]: field.value }));
    return el("label", { class: "field" }, REMARKS[name], field);
  });
  const summary = el("summary", {}, REMARKS.title);
  const node = /** @type {HTMLDetailsElement} */ (
    el("details", { class: "part remarks" }, summary, el("div", {}, doubt.node, ...fields))
  );
  node.open = isMarked(grade);
  return node;
}

/**
 * Show what the grade says now. A field already holds what the person types in it, so only a change of another tab
 * writes here.
 * @param {Grade} grade
 */
export function followRemarks(grade) {
  /** @type {HTMLInputElement} */ (byId("doubt")).checked = grade.hasDoubt;
  for (const name of FIELDS) {
    const field = /** @type {HTMLTextAreaElement} */ (byId(name));
    if (field.value !== grade[name]) field.value = grade[name];
  }
}
