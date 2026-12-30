/* The Explore tab. It is the only screen that asks for the chart library, once its first drawing is on the screen: the
 * library is long to load, and a visitor can choose before it is there.
 */

import { describeSize } from "../calc/summary.js";
import { prepareLibrary } from "../parts/chart.js";
import { el } from "../parts/dom.js";

/** @type {import("./frame.js").Screen} */
export const explore = {
  name: "explore",
  label: "Explore",
  draw: (data) => {
    // A frame is drawn just after its callback, so the task that follows it comes after the drawing.
    requestAnimationFrame(() => setTimeout(prepareLibrary));
    return [
      el("h1", {}, "Explore"),
      el(
        "p",
        { class: "lead" },
        "Right answers round by round, one line for each model, and every measure in a table.",
      ),
      el("p", { class: "count" }, describeSize(data)),
    ];
  },
};
