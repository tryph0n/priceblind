/* A share of the questions, with its range. */

/** The normal quantile of a range at 95%. */
const Z = 1.959963984540054;

/**
 * A part of the questions, from 0 to 1. `low` and `high` are its Wilson range at 95%, as the NIST handbook gives it:
 * https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm
 * The tab Data says this rule: "range" in results_page/words/dataset.py.
 * @param {number} seen
 * @param {number} total
 * @returns {{ value: number | null, low: number | null, high: number | null }}
 */
export function makeShare(seen, total) {
  if (total === 0) return { value: null, low: null, high: null };
  const value = seen / total;
  const square = (Z * Z) / total;
  const middle = value + square / 2;
  const half = Z * Math.sqrt((value * (1 - value)) / total + square / (4 * total));
  return {
    value,
    low: Math.max(0, (middle - half) / (1 + square)),
    high: Math.min(1, (middle + half) / (1 + square)),
  };
}
