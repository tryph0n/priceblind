import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { describeSize } from "./frame.js";

/** @type {import("./frame.js").Screen} */
export const answers = {
  name: "answers",
  title: "answers.title",
  draw: (data) => [
    el("h1", {}, say(data.words, "answers.title")),
    el("p", { class: "lead" }, say(data.words, "answers.lead")),
    el("p", { class: "count" }, describeSize(data)),
  ],
};
