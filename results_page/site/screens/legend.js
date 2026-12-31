/* What the squares of the results mean, above each place that shows them. */

import { el } from "../parts/dom.js";
import { drawSquare } from "../parts/marks.js";
import { say } from "../parts/words.js";

/**
 * @param {import("../data/load.js").Data["words"]} words
 * @param {boolean} hasUngraded "Not graded" is there only when a square says it
 */
export function drawLegend(words, hasUngraded) {
  const item = (/** @type {string} */ name, /** @type {SVGElement} */ square) =>
    el("li", {}, square, say(words, `answers.legend_${name}`));
  return el(
    "ul",
    { class: "legend" },
    item("right", drawSquare("right")),
    item("half", drawSquare("half")),
    item("wrong", drawSquare("wrong")),
    item("fault", drawSquare("right", true)),
    ...(hasUngraded ? [item("not_graded", drawSquare(null))] : []),
  );
}
