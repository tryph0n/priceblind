import { describeSize } from "../calc/summary.js";
import { DATASET } from "../data/load.js";
import { el } from "../parts/dom.js";

/** @type {import("./frame.js").Screen} */
export const dataset = {
  name: "data",
  label: "Data",
  draw: (data) => [
    el("h1", {}, "Data"),
    el("p", { class: "lead" }, "Everything that is needed to study these results without this page."),
    el("p", { class: "count" }, describeSize(data)),
    el("p", {}, el("a", { href: DATASET }, "Open the dataset")),
  ],
};
