/* Where the parts of the page to grade go: one column on a phone, the grades beside the answer from 48rem, and from 76rem
 * the list of the numbers at the left too. The script puts each part in its place, and not the style, so that the keyboard
 * and a screen reader follow the order of the screen.
 */

import { el } from "../parts/dom.js";

/** From this width the grades are beside the answer, and the expected answer is with them: `48rem` of grade-read.css. */
export const WIDE = matchMedia("(min-width: 48rem)");
/** From this width the list of the numbers stays open: `76rem` of grade-numbers.css. */
export const DESK = matchMedia("(min-width: 76rem)");

/**
 * The parts, from the top. A gesture draws again those that can change with it, and never the expected answer, which can
 * be open or scrolled, the grades of a former set, which the person can be copying, nor the remarks, where they can be
 * typing.
 */
const PARTS = /** @type {const} */ ([
  "where",
  "peek",
  "former",
  "notices",
  "asked",
  "key",
  "screen",
  "written",
  "kinds",
  "remarks",
  "pass",
  "form",
]);
/** @typedef {Record<typeof PARTS[number], HTMLElement>} Parts */

export function makeParts() {
  return /** @type {Parts} */ (Object.fromEntries(PARTS.map((name) => [name, el("div", { class: `of-${name}` })])));
}

/**
 * Put each part in its place for the width of the window. A phone can turn while the person types a remark: the field is
 * then moved, and keeps the focus.
 * @param {HTMLElement} main
 * @param {Parts} parts
 * @param {HTMLElement} index the list of the numbers
 * @param {HTMLDialogElement} sheet its place while the window has no room for it
 */
export function arrange(main, parts, index, sheet) {
  const held = document.activeElement;
  const { where, peek, former, notices, asked, key, screen, written, kinds, remarks, pass, form } = parts;
  const read = WIDE.matches
    ? [former, notices, asked, screen, written]
    : [former, notices, asked, key, screen, written, kinds, remarks];
  const judge = WIDE.matches ? [key, form, kinds, remarks, pass] : [pass, form];
  if (DESK.matches) sheet.close();
  else sheet.append(index);
  main.replaceChildren(
    el("div", { class: "place" }, where, peek),
    ...(DESK.matches ? [el("div", { class: "side" }, index)] : []),
    el("div", { class: "open-answer" }, el("div", { class: "read" }, ...read), el("div", { class: "judge" }, ...judge)),
  );
  if (held instanceof HTMLElement) held.focus({ preventScroll: true });
}
