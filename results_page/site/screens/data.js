import { DATASET } from "../data/load.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { describeSize } from "./frame.js";

/** @type {import("./frame.js").Screen} */
export const dataset = {
  name: "data",
  title: "dataset.title",
  draw: (data) => [
    el("h1", {}, say(data.words, "dataset.title")),
    el("p", { class: "lead" }, say(data.words, "dataset.lead")),
    el("p", { class: "count" }, describeSize(data)),
    el("p", {}, el("a", { href: DATASET }, say(data.words, "dataset.open"))),
  ],
};
