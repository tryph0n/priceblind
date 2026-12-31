/* The marks of the page: the point of each line, and the bar of each result. */

import { svg } from "./dom.js";

/** The colour and the shape of each line, in their order: a model keeps its own in the whole page. */
export const LOOKS = [
  { colour: "var(--line-1)", shape: "circle" },
  { colour: "var(--line-2)", shape: "square" },
  { colour: "var(--line-3)", shape: "triangle-up" },
  { colour: "var(--text)", shape: "diamond" },
];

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

/** How much of the bar is full for each result. */
const FILLED = { right: 12, flawed: 6, half: 6, wrong: 0, failed: 0 };

/**
 * The sign of a result, to put before its words: a bar, full, half full or empty, and red with a slash when the answer
 * has a false or dangerous statement. It is wider than high, so that it is not read as the box of a choice beside it.
 * @param {keyof typeof FILLED | null} result null: nobody graded the answer
 * @param {boolean} [hasFault]
 */
export function drawResultMark(result, hasFault = false) {
  const colour = hasFault ? "var(--fault)" : result === null ? "var(--quiet)" : "var(--link)";
  const line = { stroke: colour, "stroke-width": "2" };
  const parts = [
    svg("path", { d: "M1 3h14v10h-14z", fill: "var(--page)" }),
    svg("path", {
      d: "M2 4h12v8h-12z",
      fill: "none",
      ...line,
      ...(result === null ? { "stroke-dasharray": "2" } : {}),
    }),
  ];
  if (hasFault) parts.push(svg("path", { d: "M3 11l10-6", ...line, "stroke-width": "2.5" }));
  else if (result !== null)
    parts.push(svg("path", { d: `M2 4h${FILLED[result]}v8h-${FILLED[result]}z`, fill: colour }));
  return drawSign("result-mark", ...parts);
}

/**
 * A small drawing with its words beside it, so a screen reader passes over it.
 * @param {string} name of its class
 * @param {...Node} parts
 */
function drawSign(name, ...parts) {
  return svg("svg", { class: name, viewBox: "0 0 16 16", width: "16", height: "16", "aria-hidden": "true" }, ...parts);
}
