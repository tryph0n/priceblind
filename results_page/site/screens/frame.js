/* What is round the three tabs: the tabs themselves, the band of invented rounds, and the sentence of a problem. */

import { summarise } from "../calc/summary.js";
import { DATASET, PROBLEMS } from "../data/load.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { goToTab } from "../state/change.js";
import { countRounds } from "./rounds.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/state.js").State} State */

/**
 * A tab. `title` is the word of its link and of its title. `draw` gets the data, the choices of the visitor, and the
 * function that shows the page with other ones. A node that it gives again stays in place.
 * @typedef {{ name: State["tab"], title: string, draw: (opened: import("../data/opened.js").Opened, state: State, show: import("../state/store.js").Show) => Node[] }} Screen
 */

/**
 * Put the links of the tabs in the header, and give back a function that brings them up to date with a state. The links
 * stay, so that the one just used keeps the focus. Each one is the address of its tab with the present choices, so that
 * it also opens in a new window.
 * @param {HTMLElement} nav
 * @param {Screen[]} screens
 * @param {Data} data
 */
export function drawTabs(nav, screens, data) {
  const tabs = screens.map(({ name, title }) => ({ name, link: el("a", {}, say(data.words, title)) }));
  nav.replaceChildren(...tabs.map(({ link }) => link));
  return (/** @type {State} */ state) => {
    for (const { name, link } of tabs) {
      link.setAttribute("href", write(data, goToTab(data, state, name)));
      if (name === state.tab) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
  };
}

/**
 * What the page could not follow in the address, one sentence for each.
 * @param {Data} data
 * @param {import("../state/settle.js").Problem[]} problems
 */
export function drawLinkProblems({ words }, problems) {
  if (problems.length === 0) return [];
  const sentences = problems.map(({ word, values }) => el("p", {}, say(words, `address.${word}`, values)));
  return [el("div", { role: "alert" }, ...sentences)];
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
  const { models: number, first, last } = summarise(data);
  const models = countModels(data, number);
  if (data.rounds.length === 1) return say(data.words, "frame.one_round", { day: first, models });
  const rounds = countRounds(data.words, data.rounds);
  return say(data.words, "frame.rounds", { rounds, first, last, models });
}

/**
 * "1 model", or "5 models".
 * @param {Data} data
 * @param {number} number
 */
export function countModels({ words }, number) {
  return number === 1 ? say(words, "frame.one_model") : say(words, "frame.models", { number });
}

/** The line that shows while the rounds load. The tests wait to see it go. */
export function drawLoading() {
  return [el("p", { role: "status" }, "Loading the rounds")];
}

/**
 * The sentence of a problem. Another form of the data is cured by a reload, and the others by the dataset. Its link is
 * in a new tab, because its site refuses to open inside the page of a Space.
 * @param {keyof typeof PROBLEMS} problem
 */
export function drawProblem(problem) {
  const sentence = el("p", { role: "alert" }, PROBLEMS[problem]);
  if (problem === "mismatch") return [sentence];
  return [
    sentence,
    el("p", {}, el("a", { href: DATASET, target: "_blank" }, "The same rounds are in the dataset (new tab)")),
  ];
}
