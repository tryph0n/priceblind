/* The keys of the page to grade: which control a key stands for. A key does what a click on its control does, and nothing
 * more, so that a grade given with the keyboard cannot differ from one given with a finger.
 */

import { KINDS } from "./grade.js";

/**
 * What has the focus: a field to type in, a radio button, a choice of the grade that is on, another control, or none of
 * them.
 * @typedef {"text" | "radio" | "chosen" | "control" | "page"} Focus
 */
/** @typedef {"shiftKey" | "ctrlKey" | "altKey" | "metaKey"} Held */
/**
 * @typedef {Pick<KeyboardEvent, "key" | "code" | Held | "repeat" | "isComposing">} Key
 */

/** The number field, which a key opens and does not press. */
export const GO_TO = "go-to";

/** @type {Record<string, string>} */
const LETTERS = { c: "answered-2", p: "answered-1", r: "answered-0", a: "mistake-no", u: "mistake-yes", n: GO_TO };
/** @type {Record<string, string>} */
const ARROWS = { ArrowLeft: "before", ArrowRight: "after" };
/** The choices of a mistake, in their order on the screen: 1 is the first. */
const CHOICES = [...KINDS.map((kind) => `kind-${kind}`), "is-other-amount"];

/**
 * The id of the control that a key presses, or null when the key is not one of the page.
 * @param {Key} pressed
 * @param {Focus} focus
 */
export function findControl({ key, code, shiftKey, ctrlKey, altKey, metaKey, repeat, isComposing }, focus) {
  if (ctrlKey || altKey || metaKey || repeat || isComposing || focus === "text") return null;
  const isDigit = /^[1-6]$/.test(key);
  if (shiftKey && !isDigit) return null; // a French keyboard needs Shift for a digit
  // On a control, the browser presses that one. On a choice that is on, this would take it back: Space does that.
  if (key === "Enter") return focus === "page" || focus === "chosen" ? "pass" : null;
  if (key in ARROWS) return focus === "radio" ? null : ARROWS[key];
  // The row of the digits gives "&", "é" and so on on a French keyboard: there, the place of the key says the digit.
  const digit = isDigit ? key : /^Digit([1-6])$/.exec(code)?.[1];
  return LETTERS[key.toLowerCase()] ?? (digit ? CHOICES[Number(digit) - 1] : null);
}
