/* On a phone, the expected answer leaves the window while the person reads what the customer got. This line keeps it
 * under the bar: a touch opens it whole. */

import { keepAmounts } from "../calc/amounts.js";
import { el } from "../parts/dom.js";
import { READ } from "./grade-words.js";

/** The key that is under the bar is out of view too. */
const UNDER_THE_BAR = { rootMargin: "-64px 0px 0px" };

/**
 * Fold the line again: open, it can hide the place that the page leads to.
 * @param {HTMLElement} place where the line is
 */
export function closePeek(place) {
  place.querySelector("button")?.setAttribute("aria-expanded", "false");
}

/**
 * @param {string} key the expected answer
 * @param {HTMLElement} drawn where the page shows it
 */
export function drawPeek(key, drawn) {
  const button = el(
    "button",
    { type: "button", "aria-expanded": "false" },
    el("b", {}, READ.peek),
    " ",
    keepAmounts(key),
  );
  button.addEventListener("click", () => {
    button.setAttribute("aria-expanded", String(button.getAttribute("aria-expanded") !== "true"));
  });
  const peek = el("div", { class: "peek", hidden: "" }, button);
  // The line comes once the last words of the key are above it, and never while the key is still to come below.
  const watch = new IntersectionObserver(([{ isIntersecting, boundingClientRect }]) => {
    if (!peek.isConnected) watch.disconnect();
    else peek.hidden = isIntersecting || boundingClientRect.top > 0;
  }, UNDER_THE_BAR);
  watch.observe(drawn);
  return peek;
}
