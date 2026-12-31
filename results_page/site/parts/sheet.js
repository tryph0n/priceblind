/* A sheet over the page, as tall as the window, for what a person looks up and then leaves. The browser keeps the keyboard
 * in it, closes it with Escape, and gives the focus back. */

import { el } from "./dom.js";

/**
 * @param {string} title
 * @param {string} close the name of the button that closes it
 */
export function makeSheet(title, close) {
  const button = el("button", { type: "button", class: "link" }, close);
  const head = el("header", {}, el("h2", {}, title), button);
  const sheet = /** @type {HTMLDialogElement} */ (el("dialog", { class: "sheet", "aria-label": title }, head));
  button.addEventListener("click", () => sheet.close());
  // Its content covers the sheet: only a click beside it, on the page behind, is on the sheet itself.
  sheet.addEventListener("click", ({ target }) => {
    if (target === sheet) sheet.close();
  });
  return sheet;
}
