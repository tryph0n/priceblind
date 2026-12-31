/* The way out of the page to grade: one button that copies the grades as a text, and a file as the other way. */

import { el } from "../parts/dom.js";
import { copyText, saveFile } from "../parts/hand-over.js";
import { SEND, writeCopied, writeSaved, writeToCopy } from "./grade-send-words.js";

/** @typedef {ReturnType<typeof makeSend>} Send */

/**
 * The same nodes for the whole visit: the page moves them, and `follow` makes them say the present grades.
 * @param {import("../state/copies.js").Copies} copies
 * @param {{ set: string, total: number }} data
 * @param {import("./grade-send-words.js").Names} names
 */
export function makeSend(copies, { set, total }, names) {
  const button = /** @type {HTMLButtonElement} */ (el("button", { type: "button", class: "main-button" }, names.copy));
  const file = /** @type {HTMLButtonElement} */ (el("button", { type: "button", class: "link" }, names.file));
  const [now, said, byHand] = [el("p", { class: "quiet" }), el("p", { role: "status" }), el("div")];
  const tell = (/** @type {string} */ text) => {
    now.replaceChildren();
    said.textContent = text;
  };
  const tellTaken = (/** @type {string} */ text) => tell(addBegun(text, copies.write().begun, names));
  /** @param {number | null} [open] the answer on the screen: the person is on it, so it is named only once they copy */
  const follow = (open = null) => {
    const { text, graded, begun, isEmpty } = copies.write();
    button.disabled = isEmpty;
    file.disabled = isEmpty;
    if (byHand.querySelector("textarea")?.value === text) return; // the person may be copying it
    byHand.replaceChildren();
    said.textContent = "";
    const isLeft = !copies.hasLast();
    const state = copies.isDone() ? SEND.same : isLeft ? writeToCopy(graded, total) : SEND.changed;
    const others = begun.filter((number) => number !== open);
    now.textContent = addBegun(isEmpty ? SEND.nothing : state, others, names);
  };
  const copy = async () => {
    const { text, graded } = copies.write();
    const keep = () => {
      copies.keep(text);
      tellTaken(writeCopied(graded));
    };
    byHand.replaceChildren();
    if (await copyText(text)) {
      keep();
      return;
    }
    tell(names.refused);
    byHand.append(showText(text, keep));
    selectAll(byHand);
    said.scrollIntoView({ block: "nearest" }); // the text took the window, and it says what to do with it
  };
  button.addEventListener("click", copy);
  file.addEventListener("click", () => {
    const { text, graded } = copies.write();
    saveFile(`notes-priceblind-${set}.txt`, "text/plain", text);
    copies.keep(text);
    byHand.replaceChildren();
    tellTaken(writeSaved(graded));
  });
  follow();
  return { node: el("div", { class: "send" }, button, now, said, byHand, file), follow, copy };
}

/**
 * @param {string} text
 * @param {number[]} begun the answers that are not in the copy because their grade is not whole
 * @param {import("./grade-send-words.js").Names} names
 */
function addBegun(text, begun, names) {
  return begun.length > 0 ? `${text} ${names.begun(begun)}` : text;
}

/**
 * The text to copy by hand. A copy of a part of it is not a copy of the grades.
 * @param {string} text
 * @param {() => void} keep
 */
function showText(text, keep) {
  const field = /** @type {HTMLTextAreaElement} */ (
    el("textarea", { readonly: "", rows: "5", "aria-label": SEND.text })
  );
  field.value = text;
  field.addEventListener("copy", () => {
    if (field.selectionStart === 0 && field.selectionEnd === field.value.length) keep();
  });
  return field;
}

/** @param {HTMLElement} place */
function selectAll(place) {
  const field = place.querySelector("textarea");
  field?.focus();
  field?.select();
}
