/* Grading with the keyboard: the listener, and the setting that turns the keys off (WCAG 2.2, 2.1.4: a letter alone can be
 * pressed by mistake, or by a program that writes what a person says).
 */

import { findControl, GO_TO } from "../calc/keys.js";
import { byId, el } from "../parts/dom.js";
import { makeRow } from "../parts/options.js";
import { readText, writeText } from "../state/storage.js";
import { KEYS, writePressed } from "./grade-words.js";

const SAVED = "priceblind.keys";

/**
 * Follow the keys of the page.
 * @param {HTMLElement} main it shows the keys on the controls while they are on
 * @param {HTMLElement} heard where a screen reader is told what a key did, away from the focus
 * @returns {HTMLElement} the setting
 */
export function followKeys(main, heard) {
  const { node, input } = makeRow("checkbox", "keys", KEYS.name);
  const turn = () => main.classList.toggle("has-keys", input.checked);
  node.classList.add("is-usual");
  input.checked = readText(SAVED) !== "off";
  input.addEventListener("change", () => {
    writeText(SAVED, input.checked ? "on" : "off");
    turn();
  });
  turn();
  document.addEventListener("keydown", (event) => {
    const focus = findFocus(event.target);
    // Held, Enter would press the control that its first press led to.
    if (event.repeat && event.key === "Enter" && focus !== "text") event.preventDefault();
    if (!input.checked || document.querySelector("dialog[open]")) return;
    const id = findControl(event, focus);
    if (!id || !document.getElementById(id)) return;
    event.preventDefault();
    // Pressed twice, the last key of a grade would begin the next one.
    if (!main.classList.contains("is-just-open")) press(id, heard);
  });
  const list = KEYS.list.map(({ keys, means }) =>
    el("div", {}, el("dt", {}, ...keys.flatMap((key) => [el("kbd", {}, key), " "])), el("dd", {}, means)),
  );
  return el("section", { class: "group of-keys", "aria-label": KEYS.name }, node, el("dl", {}, ...list));
}

/**
 * @param {EventTarget | null} target
 * @returns {import("../calc/keys.js").Focus}
 */
function findFocus(target) {
  if (!(target instanceof Element)) return "page";
  if (target.matches("textarea, input:not([type=checkbox], [type=radio])")) return "text";
  if (target.matches("[type=radio]")) return "radio";
  if (target.matches(".open-answer :is([aria-pressed=true], :checked)")) return "chosen";
  return target.closest("button, a, input, summary") ? "control" : "page";
}

/**
 * @param {string} id
 * @param {HTMLElement} heard
 */
function press(id, heard) {
  const address = location.hash;
  if (id === GO_TO) {
    if (byId(id).closest("dialog")) byId("where").click();
    byId(id).focus();
    return;
  }
  byId(id).click();
  const control = document.getElementById(id); // drawn again
  const isOn = control instanceof HTMLInputElement ? control.checked : control?.getAttribute("aria-pressed") === "true";
  const isChoice = control instanceof HTMLInputElement || control?.hasAttribute("aria-pressed");
  if (!control || !isChoice || location.hash !== address) return; // another answer opened, and the page said it
  if (control instanceof HTMLInputElement) control.scrollIntoView({ block: "nearest" }); // the choices can be out of view
  const name = control.closest(".row")?.querySelector(".name")?.firstChild ?? control;
  heard.textContent = `${writePressed(name.textContent ?? "", isOn)} ${heard.textContent}`.trim();
}
