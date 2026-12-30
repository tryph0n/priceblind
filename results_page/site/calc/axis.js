/* The axis of a measure: its two ends, and the figures written along it. */

import { fillForm, isShare } from "./figure.js";

/** @typedef {import("../data/load.js").Measure} Measure */

const WHOLE = { top: 1, step: 0.25 };
/** The ends of the axis of small shares. A share over the last one has the whole axis, so that its height is true. */
const SMALL = [
  { top: 0.02, step: 0.005 },
  { top: 0.05, step: 0.01 },
  { top: 0.1, step: 0.02 },
  { top: 0.2, step: 0.05 },
  { top: 0.3, step: 0.1 },
];
const MOST_STEPS = 5;

/**
 * The axis of a measure, from 0 to a round number over all the values. A share has the whole axis, 0 to 100%, but when
 * all of them are small: `isCut` then says that the axis stops before 100%.
 * @param {Measure} measure
 * @param {number} highest the highest value, or end of a range, to be drawn
 */
export function makeAxis(measure, highest) {
  const isPart = isShare(measure);
  const { top, step } = isPart ? (SMALL.find((one) => highest <= one.top) ?? WHOLE) : roundUp(highest);
  const scale = isPart ? 100 : 1;
  const decimals = Number.isInteger(step * scale) ? 0 : Math.max(measure.decimals, countDecimals(step * scale));
  const count = Math.round(top / step);
  const steps = Array.from({ length: count + 1 }, (_, index) => {
    const value = (index / count) * top; // the last one is the top itself: 3 * 0.1 is over 0.3, and is not drawn
    return { value, text: fillForm(measure, (value * scale).toFixed(decimals)) };
  });
  return { limits: /** @type {[number, number]} */ ([0, top]), steps, isCut: isPart && top < 1 };
}

/**
 * The first round number over an amount, in a few steps of 1, 2, 2.5 or 5, or of these times 10, 100, 0.1 and so on.
 * @param {number} highest
 */
function roundUp(highest) {
  if (highest === 0) return { top: 1, step: 1 };
  const power = 10 ** Math.floor(Math.log10(highest / MOST_STEPS));
  const step = [1, 2, 2.5, 5, 10].map((one) => one * power).find((one) => one * MOST_STEPS >= highest) ?? 10 * power;
  return { top: Math.ceil(highest / step) * step, step };
}

/** @param {number} step */
function countDecimals(step) {
  return step.toPrecision(2).replace(/0+$/, "").split(".")[1]?.length ?? 0;
}
