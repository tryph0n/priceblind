import { describeSize } from "../calc/summary.js";
import { el } from "../parts/dom.js";

/** @type {import("./frame.js").Screen} */
export const answers = {
  name: "answers",
  label: "Answers",
  draw: (data) => [
    el("h1", {}, "Answers"),
    el("p", { class: "lead" }, "The answers of one model in one round: the result first, then each question."),
    el("p", { class: "count" }, describeSize(data)),
  ],
};
