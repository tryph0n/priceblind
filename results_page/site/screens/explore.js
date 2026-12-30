import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { describeSize } from "./frame.js";

/** @type {import("./frame.js").Screen} */
export const explore = {
  name: "explore",
  title: "explore.title",
  draw: (data) => [
    el("h1", {}, say(data.words, "explore.title")),
    el("p", { class: "lead" }, say(data.words, "explore.lead")),
    el("p", { class: "count" }, describeSize(data)),
  ],
};
