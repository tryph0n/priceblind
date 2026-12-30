/* What the two forms of chart share: the look of a point, the axis of a measure and the widths of the texts. It comes with
 * the forms, after the opening of the page.
 */

import { LOOKS } from "./marks.js";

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

/**
 * What is behind the point that the page describes: yellow only when the visitor chose it.
 * @param {{ byReader: boolean }} [chosen]
 */
export function showBand(chosen) {
  return chosen?.byReader ? "var(--chosen-band)" : "var(--shown-band)";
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
