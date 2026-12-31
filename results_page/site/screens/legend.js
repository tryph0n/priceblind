/* What the result marks of the results mean, above each place that shows them. */

import { el } from "../parts/dom.js";
import { drawResultMark } from "../parts/marks.js";
import { say } from "../parts/words.js";

/**
 * @param {import("../data/load.js").Data["words"]} words
 * @param {boolean} hasUngraded "Not graded" is there only when a mark says it
 */
export function drawLegend(words, hasUngraded) {
  const item = (/** @type {string} */ name, /** @type {SVGElement} */ mark) =>
    el("li", {}, mark, say(words, `answers.legend_${name}`));
  return el(
    "ul",
    { class: "legend" },
    item("right", drawResultMark("right")),
    item("half", drawResultMark("half")),
    item("wrong", drawResultMark("wrong")),
    item("fault", drawResultMark("right", true)),
    ...(hasUngraded ? [item("not_graded", drawResultMark(null))] : []),
  );
}
