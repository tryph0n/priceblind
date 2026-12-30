import { describeSize } from "../calc/summary.js";
import { el } from "../parts/dom.js";

/** @type {import("./frame.js").Screen} */
export const explore = {
  name: "explore",
  label: "Explore",
  draw: (data) => [
    el("h1", {}, "Explore"),
    el("p", { class: "lead" }, "Right answers round by round, one line for each model, and every measure in a table."),
    el("p", { class: "count" }, describeSize(data)),
  ],
};
