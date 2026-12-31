/* What the form `shops` of results_page/charts.py needs, worked out from the figures and from the width. */

import { EDGE, findWidest, LEADING, showAxis, showBand, showPoint } from "./form.js";
import { wrapName } from "./names.js";

/**
 * @typedef {object} Shops one round
 * @property {{ name: string, points: ShopPoint[] }[]} shops in their order, each with the lines in the same order
 * @property {import("./form.js").Axis} axis
 * @property {{ shop: number, point: number, byReader: boolean }} [chosen] the point that has a band behind it
 */

/**
 * @typedef {object} ShopPoint
 * @property {number} look its place in LOOKS
 * @property {string} text what is at the end of the row: the figure, or why there is none
 * @property {number | null} [value] none when there are too few questions
 * @property {number | null} [low]
 * @property {number | null} [high]
 * @property {boolean} [hollow]
 */

const BETWEEN = 16; // between the texts of two shops, and from the names to the plot

/**
 * @param {Shops} figures
 * @param {number} place the width of the place of the chart
 * @param {import("./form.js").Sizes} sizes
 * @param {import("./form.js").Measure} measure
 * @returns {import("./form.js").Layout}
 */
export function layShops({ shops, axis, chosen }, place, sizes, measure) {
  const leading = sizes.size * LEADING;
  const names = shops.map(({ name }) => wrapName(name, Math.max(84, Math.min(240, place * 0.3)), measure));
  const ends = shops.flatMap(({ points }) =>
    points.map(({ text, value }) => measure(text, typeof value !== "number" ? 400 : sizes.strong)),
  );
  const left = Math.ceil(findWidest(names.flat(), measure)) + BETWEEN;
  const right = Math.ceil(Math.max(0, ...ends)) + BETWEEN + 2;
  const width = Math.max(1, place - left - right);
  /** @type {Record<"rows" | "points" | "names" | "figures" | "chosen", object[]>} */
  const data = { rows: [], points: [], names: [], figures: [], chosen: [] };
  let top = 0;
  shops.forEach(({ points }, index) => {
    const height = Math.max(names[index].length * leading, points.length * sizes.lane) + BETWEEN;
    const middle = top + height / 2;
    names[index].forEach((text, row) => {
      data.names.push({ text, x_px: -left, y_px: middle + (row - (names[index].length - 1) / 2) * leading });
    });
    points.forEach(({ look, text, value, low, high, hollow }, lane) => {
      const y_px = middle + (lane - (points.length - 1) / 2) * sizes.lane;
      const end = { text, x_px: width + BETWEEN, y_px };
      if (typeof value !== "number") data.names.push(end);
      else {
        data.figures.push(end);
        // An amount has no range. Without a number, the drawing would start one at 0.
        data.points.push({ value, low: low ?? value, high: high ?? value, y_px, ...showPoint(look, hollow) });
        if (index === chosen?.shop && lane === chosen.point)
          data.chosen.push({ x_px: 0, y_px: y_px - sizes.lane / 2, end_px: y_px + sizes.lane / 2 });
      }
    });
    top += height;
    data.rows.push({ x_px: -left, y_px: top });
  });
  const over = Math.ceil(leading) + sizes.label_gap + EDGE; // for the texts of the axis
  const padding = { left, right, top: over, bottom: 2 };
  return { width, height: top, padding, signals: { ...showAxis(axis), band: showBand(chosen) }, data };
}
