/* The list of the answers: its legend, one row for each question, and the button that shows the rows after the first
 * ones. The page scrolls it, never a frame of its own: in a frame, the legend would leave with the page.
 */

import { el } from "../parts/dom.js";
import { drawSquare } from "../parts/marks.js";
import { joinWords, say } from "../parts/words.js";
import { describeRow } from "./answer-words.js";

/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./answer-words.js").Row} Row */

/** How many rows come first. */
const FIRST = 22;

const COLUMNS = ["result", "question", "shop", "kind", "removed", "wait"];

/**
 * @param {Opened} opened
 * @param {{ lines: QuestionLine[], source: string | null }} asked the rows, in their order
 * @param {{ isWhole: boolean, onWhole: () => void }} shown are all the rows there from the start? `onWhole` is called
 *   when the visitor asks for them
 * @returns {Node[]}
 */
export function drawTable(opened, { lines, source }, { isWhole, onWhole }) {
  const { words } = opened.data;
  const rows = lines.map((line) => describeRow(opened, line, source));
  const draw = (/** @type {number} */ from, /** @type {number} */ to) =>
    rows.slice(from, to).map((row, index) => drawRow(row, nameRow(lines[from + index])));
  const legend = drawLegend(words, rows);
  const heads = el("thead", { role: "rowgroup" }, drawHeads(words));
  const body = el("tbody", { role: "rowgroup" }, ...draw(0, isWhole ? rows.length : FIRST));
  const table = el("table", { role: "table", "aria-label": say(words, "answers.list") }, heads, body);
  const node = el("div", { class: "answer-list" }, legend, table);
  keepHeights(node, { "--legend": legend, "--heads": heads });
  const others = rows.length - FIRST;
  if (isWhole || others <= 0) return [node];

  const word = others === 1 ? "answers.show_other" : "answers.show_others";
  const button = el("button", { type: "button", class: "show-others" }, say(words, word, { number: others }));
  button.addEventListener("click", () => {
    const added = draw(FIRST, rows.length);
    body.append(...added);
    added[0].focus(); // before the button goes, so that the focus is never lost
    button.remove();
    onWhole();
  });
  return [node, button];
}

/**
 * The `id` of a row: the way back to it from its answer.
 * @param {Pick<QuestionLine, "shop_id" | "question_id">} line
 */
export function nameRow({ shop_id, question_id }) {
  return `answer-${shop_id}-${question_id}`;
}

/**
 * What the squares mean. "Not graded" is there only when a row has its square.
 * @param {Data["words"]} words
 * @param {Row[]} rows
 */
function drawLegend(words, rows) {
  const item = (/** @type {string} */ name, /** @type {SVGElement} */ square) =>
    el("li", {}, square, say(words, `answers.legend_${name}`));
  return el(
    "ul",
    { class: "legend" },
    item("right", drawSquare("right")),
    item("half", drawSquare("half")),
    item("wrong", drawSquare("wrong")),
    item("fault", drawSquare("right", true)),
    ...(rows.some(({ result }) => result === null) ? [item("not_graded", drawSquare(null))] : []),
  );
}

/** @param {Data["words"]} words */
function drawHeads(words) {
  const heads = COLUMNS.map((name) =>
    el("th", { role: "columnheader", scope: "col", class: `of-${name}` }, say(words, `answers.head_${name}`)),
  );
  return el("tr", { role: "row" }, ...heads);
}

/**
 * One row. The roles are written, because a phone shows the row as a block and the browser would then forget them.
 * @param {Row} row
 * @param {string} id
 */
function drawRow(row, id) {
  /** @type {Record<string, (string | Node)[]>} */
  const cells = {
    result: [drawResult(row)],
    question: [
      el("span", { lang: row.language }, row.question),
      ...(row.more === null ? [] : [" ", el("span", { class: "quiet" }, row.more)]),
    ],
    shop: [row.shop],
    kind: [row.kind],
    removed: row.removed === 0 ? [] : [String(row.removed)],
    wait: row.wait === null ? [] : [row.wait],
  };
  const drawn = COLUMNS.map((name) => el("td", { role: "cell", class: `of-${name}` }, ...cells[name]));
  return el("tr", { role: "row", id, tabindex: "-1" }, ...drawn);
}

/**
 * The square, then in words what it says and the exact faults.
 * @param {Row} row
 */
function drawResult({ result, words, faults, tries, note }) {
  const hasFault = faults.length > 0;
  const fault = [...(hasFault ? [joinWords(faults)] : []), ...(tries === null ? [] : [tries])].join(" ");
  const said = el("span", {}, words);
  if (hasFault) said.append(", ", el("strong", {}, fault));
  if (note !== null) said.append(", ", el("span", { class: "quiet" }, note));
  return el("div", { class: "sign" }, drawSquare(result, hasFault), said);
}

/**
 * Keeps the height of what stays at the top, for the styles: the heads stay under the legend, whose words can take
 * several lines, and a row that gets the focus stops under both.
 * @param {HTMLElement} node
 * @param {Record<string, Element>} parts
 */
function keepHeights(node, parts) {
  const observer = new ResizeObserver(() => {
    for (const [name, part] of Object.entries(parts)) {
      node.style.setProperty(name, `${part.getBoundingClientRect().height}px`);
    }
  });
  for (const part of Object.values(parts)) observer.observe(part);
}
