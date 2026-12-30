/* What is round the three tabs: the tabs themselves, the band of invented rounds, and the sentence of a problem. */

import { summarise } from "../calc/summary.js";
import { DATASET, PROBLEMS } from "../data/load.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";

/**
 * A tab. `name` is in the address, and `title` is the word of its link and of its title.
 * @typedef {{ name: string, title: string, draw: (data: import("../data/load.js").Data) => Node[] }} Screen
 */

/**
 * Put the links of the tabs in the header, and give back a function that marks the present one.
 * @param {HTMLElement} nav
 * @param {Screen[]} screens
 * @param {import("../data/load.js").Data} data
 */
export function drawTabs(nav, screens, { words }) {
  nav.replaceChildren(
    ...screens.map(({ name, title }) => el("a", { href: `#${name}`, "data-tab": name }, say(words, title))),
  );
  return (/** @type {string} */ name) => {
    for (const link of nav.querySelectorAll("a")) {
      if (link.dataset.tab === name) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
  };
}

/**
 * The band that says that the rounds are made up. It is empty for real ones.
 * @param {import("../data/load.js").Data} data
 */
export function drawBand({ is_invented, words }) {
  if (!is_invented) return [];
  return [el("p", {}, el("b", {}, say(words, "frame.invented")), " ", say(words, "frame.invented_why"))];
}

/**
 * "8 rounds so far, from 5 Jan 2027 to 16 Mar 2027, and 5 models."
 * @param {import("../data/load.js").Data} data
 */
export function describeSize(data) {
  const { rounds, models: number, first, last } = summarise(data);
  const models = number === 1 ? say(data.words, "frame.one_model") : say(data.words, "frame.models", { number });
  if (rounds === 1) return say(data.words, "frame.one_round", { day: first, models });
  return say(data.words, "frame.rounds", { rounds, first, last, models });
}

/** The line that shows while the rounds load: a status, which the tests wait to see go. */
export function drawLoading() {
  return [el("p", { role: "status" }, "Loading the rounds")];
}

/**
 * The sentence of a problem. Another form of the data is cured by a reload, and the others by the dataset.
 * @param {keyof typeof PROBLEMS} problem
 */
export function drawProblem(problem) {
  const sentence = el("p", { role: "alert" }, PROBLEMS[problem]);
  if (problem === "mismatch") return [sentence];
  return [sentence, el("p", {}, el("a", { href: DATASET }, "The same rounds are in the dataset"))];
}
