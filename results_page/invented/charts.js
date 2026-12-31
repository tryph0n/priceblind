/* A small page that draws the two forms of chart with invented figures. `see` serves it, the tests open it, and `build`
 * leaves it out. Its figures are fixed, and hold what is hard to draw: names that are long or that hold HTML, last
 * points within 2 points of each other, two equal points, a line that starts late, one that breaks, one that is dashed.
 */

import { drawChart } from "../parts/chart.js";
import { byId } from "../parts/dom.js";

const MODELS = [
  { name: "invented small", from: 0, behind: 0.42, end: 0.87 },
  { name: "invented-Large-Mixture-4-1T-A52B-Instruct-2703", from: 0, behind: 0.3, end: 0.874 },
  { name: "<b>invented</b> medium", from: 3, behind: 0.6, end: 0.88 },
  { name: "invented extra", from: 0, behind: 0.12, end: 0.872 },
];
const SHOPS = [
  { name: "invented garden shop", questions: 60, value: 0.9 },
  { name: "invented shop with a very long name, for bicycles and their spare parts", questions: 25, value: 0.72 },
  { name: "invented <i>stationery</i>", questions: 12, value: 0.8 },
  { name: "invented tea shop", questions: 31, value: 0.97 },
  { name: "inventedshopoflampsandlampshades", questions: 44, value: 0.55 },
];
const SHARES = {
  limits: /** @type {[number, number]} */ ([0, 1]),
  steps: [0, 0.25, 0.5, 0.75, 1].map((value) => ({ value, text: `${value * 100}%` })),
};
const ANSWERS = { models: "4", rounds: "8", shops: "4", chosen: "shown" };
const form = /** @type {HTMLFormElement} */ (document.querySelector("form"));

/** @param {number} value */
const writeShare = (value) => `${Math.round(value * 100)}%`;

/**
 * The share of a model at a round. It goes up to the share where all the models end.
 * @param {number} model
 * @param {number} round
 */
function findShare(model, round) {
  const { behind, end } = MODELS[model];
  if (round === 4 && model < 2) return 0.79; // the two are equal here
  const share = end - behind * 0.62 ** round - (round % 3 === 2 ? 0.02 : 0);
  return Math.round(share * 1000) / 1000;
}

/** @param {number} share */
const giveRange = (share) => ({ low: Math.max(0, share - 0.08), high: Math.min(1, share + 0.05) });

/**
 * @param {number} models
 * @param {number} count
 * @param {string} chosen
 * @returns {import("../parts/chart.js").LinesFigures}
 */
function makeLines(models, count, chosen) {
  const rounds = Array.from({ length: count }, (_, round) => ({
    at: `r${round + 1}`,
    name: `Round ${round + 1}`,
    day: `${(round % 28) + 1} Jan`,
    changes: [[], ["program"], ["program", "5 questions"], []][round % 4],
  }));
  const lines = MODELS.slice(0, models).map(({ name, from }, look) => {
    const start = Math.min(from, count - 1);
    const points = rounds.slice(start).map(({ at }, index) => {
      const value = findShare(look, start + index);
      return { at, value, ...giveRange(value), hollow: look === 3, breaks: look === 1 && index === 2 };
    });
    return { name, look, dashed: look === 3, points, text: writeShare(points[points.length - 1].value) };
  });
  const picked = {
    shown: { line: models - 1, at: rounds[count - 1].at, byReader: false },
    first: { line: 0, at: rounds[0].at, byReader: true },
  }[chosen];
  const label = `Invented shares of ${models} models over ${count} rounds, chosen: ${chosen}`;
  // As long as the real ones: the sentence is wider than a small phone.
  const words = ["changed since", "the model's round before"];
  const meaning = { words, mark: "A mark: a change since the model's round before" };
  return { form: "lines", label, rounds, lines, axis: SHARES, chosen: picked, meaning };
}

/**
 * @param {number} models
 * @param {number} count
 * @param {string} chosen
 * @returns {import("../parts/chart.js").ShopsFigures}
 */
function makeShops(models, count, chosen) {
  const shops = SHOPS.slice(0, count).map(({ name, questions, value }) => ({
    name,
    points: MODELS.slice(0, models).map((_, look) => {
      if (questions < 20) return { look, value: null, text: `${questions} questions` };
      const share = Math.round((value + look * 0.006) * 1000) / 1000;
      return { look, value: share, ...giveRange(share), text: writeShare(share), hollow: look === 3 };
    }),
  }));
  const picked = {
    shown: { shop: 0, point: models - 1, byReader: false },
    first: { shop: 0, point: 0, byReader: true },
  }[chosen];
  const label = `Invented shares of ${models} models in ${count} shops, chosen: ${chosen}`;
  return { form: "shops", label, shops, axis: SHARES, chosen: picked };
}

function readAnswers() {
  const { models, rounds, shops, chosen } = Object.fromEntries(new FormData(form));
  return {
    lines: makeLines(Number(models), Number(rounds), String(chosen)),
    shops: makeShops(Number(models), Number(shops), String(chosen)),
  };
}

for (const [name, most] of [
  ["models", MODELS.length],
  ["rounds", 30],
  ["shops", SHOPS.length],
]) {
  const list = /** @type {HTMLSelectElement} */ (form.elements.namedItem(String(name)));
  list.append(...Array.from({ length: Number(most) }, (_, index) => new Option(String(index + 1))));
}
for (const [name, answer] of Object.entries(ANSWERS)) {
  /** @type {HTMLSelectElement} */ (form.elements.namedItem(name)).value = answer;
}
const first = readAnswers();
const changeLines = drawChart(byId("lines"), first.lines);
const changeShops = drawChart(byId("shops"), first.shops);
form.addEventListener("change", () => {
  const changed = readAnswers();
  changeLines(changed.lines);
  changeShops(changed.shops);
});
