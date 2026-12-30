/* What is round the three tabs: the tabs themselves, the band of invented rounds, and the sentence of a problem. */

import { DATASET, PROBLEMS } from "../data/load.js";
import { el } from "../parts/dom.js";

/** @typedef {{ name: string, label: string, draw: (data: import("../data/load.js").Data) => Node[] }} Screen */

/**
 * Put the links of the tabs in the header, and give back a function that marks the present one.
 * @param {HTMLElement} nav
 * @param {Screen[]} screens
 */
export function drawTabs(nav, screens) {
  nav.replaceChildren(...screens.map(({ name, label }) => el("a", { href: `#${name}`, "data-tab": name }, label)));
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
export function drawBand(data) {
  return data.is_invented ? [el("p", {}, el("b", {}, "Invented rounds:"), " nothing here was measured")] : [];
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
