/* The marks of the page: the point of each line, and the square of each result. Then what the two forms of chart share:
 * the axis of a measure, and the widths of the texts.
 */

import { svg } from "./dom.js";

/** @typedef {import("./names.js").Measure} Measure */
/**
 * @typedef {{ size: number, strong: number, label_gap: number, least_height: number, leader: number, lane: number }}
 *   Sizes those that a form holds
 */

/**
 * @typedef {object} Axis
 * @property {[number, number]} limits the figures at its two ends
 * @property {{ value: number, text: string }[]} steps
 */

/**
 * @typedef {object} Layout what a form needs to be drawn
 * @property {number} width that of the plot, without what is round it
 * @property {number} height
 * @property {{ left: number, right: number, top: number, bottom: number }} padding
 * @property {Record<string, unknown>} signals
 * @property {Record<string, object[]>} data
 */

/** The colour and the shape of each line, in their order: a model keeps its own in the whole page. */
export const LOOKS = [
  { colour: "var(--line-1)", shape: "circle" },
  { colour: "var(--line-2)", shape: "square" },
  { colour: "var(--line-3)", shape: "triangle-up" },
  { colour: "var(--text)", shape: "diamond" },
];

/** The height of a line of text, for a text of 1. */
export const LEADING = 1.3;

/** From a text of the axis to the edge of the chart. */
export const EDGE = 4;

/**
 * @param {number} look
 * @param {boolean} [hollow]
 */
export function showPoint(look, hollow = false) {
  const { colour, shape } = LOOKS[look];
  return { colour, shape, fill: hollow ? "var(--page)" : colour, edge: hollow ? colour : "var(--page)" };
}

/** The outline of each shape of LOOKS, in a square of 16. */
const SHAPES = {
  circle: "M8 2.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 1 0 0-11z",
  square: "M3 3h10v10h-10z",
  "triangle-up": "M8 2l6.5 11.5h-13z",
  diamond: "M8 1l7 7l-7 7l-7-7z",
};

/**
 * The mark of a line, to put before its name.
 * @param {number} look
 */
export function drawMark(look) {
  const { colour, shape } = LOOKS[look];
  const d = SHAPES[/** @type {keyof typeof SHAPES} */ (shape)];
  return drawSign("mark", svg("path", { d, fill: colour, stroke: "var(--page)", "stroke-width": "1.5" }));
}

/** How much of the square is full for each result. */
const FILLED = { right: 12, flawed: 6, half: 6, wrong: 0, failed: 0 };

/**
 * The square of a result, to put before its words: full, half full or empty, and red with a bar when the answer has a
 * false or dangerous statement.
 * @param {keyof typeof FILLED | null} result null: nobody graded the answer
 * @param {boolean} [hasFault]
 */
export function drawSquare(result, hasFault = false) {
  const colour = hasFault ? "var(--fault)" : result === null ? "var(--quiet)" : "var(--link)";
  const line = { stroke: colour, "stroke-width": "2" };
  const parts = [
    svg("path", { d: "M0 0h16v16h-16z", fill: "var(--page)" }),
    svg("path", {
      d: "M2 2h12v12h-12z",
      fill: "none",
      ...line,
      ...(result === null ? { "stroke-dasharray": "2" } : {}),
    }),
  ];
  if (hasFault) parts.push(svg("path", { d: "M3 3l10 10", ...line, "stroke-width": "2.5" }));
  else if (result !== null)
    parts.push(svg("path", { d: `M2 2h${FILLED[result]}v12h-${FILLED[result]}z`, fill: colour }));
  return drawSign("square", ...parts);
}

/**
 * A small drawing with its words beside it, so a screen reader passes over it.
 * @param {string} name of its class
 * @param {...Node} parts
 */
function drawSign(name, ...parts) {
  return svg("svg", { class: name, viewBox: "0 0 16 16", width: "16", height: "16", "aria-hidden": "true" }, ...parts);
}

/** @param {Axis} axis */
export function showAxis({ limits, steps }) {
  return {
    limits,
    steps: steps.map(({ value }) => value),
    step_texts: Object.fromEntries(steps.map(({ value, text }) => [value, text])),
  };
}

/**
 * The width of the widest text, or 0.
 * @param {string[]} texts
 * @param {Measure} measure
 * @param {number} [weight]
 */
export function findWidest(texts, measure, weight) {
  return Math.max(0, ...texts.map((text) => measure(text, weight)));
}
