/* The Explore tab. It is the only screen that asks for the chart library, once its first drawing is on the screen: the
 * library is long to load, and a visitor can choose before it is there.
 */

import { prepareLibrary } from "../parts/chart.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { describeSize } from "./frame.js";

/** @type {import("./frame.js").Screen} */
export const explore = {
  name: "explore",
  title: "explore.title",
  draw: (data) => {
    // A frame is drawn just after its callback, so the task that follows it comes after the drawing.
    requestAnimationFrame(() => setTimeout(prepareLibrary));
    return [
      el("h1", {}, say(data.words, "explore.title")),
      el("p", { class: "lead" }, say(data.words, "explore.lead")),
      el("p", { class: "count" }, describeSize(data)),
    ];
  },
};
