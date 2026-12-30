/* The list of the answers: its legend, one row for each question, and the button that shows the rows after the first
 * ones. The page scrolls it, never a frame of its own: in a frame, the legend would leave with the page.
 */

import { el } from "../parts/dom.js";
import { drawSquare } from "../parts/marks.js";
import { say } from "../parts/words.js";
import { drawSign } from "./answer-sign.js";
import { describeRow } from "./answer-words.js";

/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./answer-words.js").Row} Row */
/** @typedef {{ id: string, href: string, isOpen: boolean }} Way the link of a row to its answer */

/** How many rows come first. */
const FIRST = 22;

const COLUMNS = ["result", "question", "shop", "kind", "removed", "wait"];

/**
 * @param {Opened} opened
 * @param {{ lines: QuestionLine[], source: string | null }} asked the rows, in their order
 * @param {{ isWhole: boolean, onWhole: () => void }} shown are all the rows there from the start? `onWhole` is called
 *   when they all are: the visitor asked for them, or opened an answer after the first ones
 * @param {{ present: QuestionLine | null, link: (line: QuestionLine) => string }} answer the open one, and the address
 *   that opens one
 * @returns {Node[]}
 */
export function drawTable(opened, { lines, source }, { isWhole, onWhole }, { present, link }) {
  const { words } = opened.data;
  const rows = lines.map((line) => describeRow(opened, line, source));
  const draw = (/** @type {number} */ from, /** @type {number} */ to) =>
    lines.slice(from, to).map((line, index) => {
      return drawRow(rows[from + index], { id: nameRow(line), href: link(line), isOpen: line === present });
    });
  const isAll = isWhole || (present !== null && lines.indexOf(present) >= FIRST);
  if (isAll) onWhole();
  const legend = drawLegend(words, rows);
  const heads = el("thead", { role: "rowgroup" }, drawHeads(words));
  const body = el("tbody", { role: "rowgroup" }, ...draw(0, isAll ? rows.length : FIRST));
  const table = el("table", { role: "table", "aria-label": say(words, "answers.list") }, heads, body);
  const node = el("div", { class: "answer-list" }, legend, table);
  keepHeights(node, { "--legend": legend, "--heads": heads });
  const others = rows.length - FIRST;
  if (isAll || others <= 0) return [node];

  const word = others === 1 ? "answers.show_other" : "answers.show_others";
  const button = el("button", { type: "button", class: "show-others" }, say(words, word, { number: others }));
  button.addEventListener("click", () => {
    const added = draw(FIRST, rows.length);
    body.append(...added);
    added[0].querySelector("a")?.focus(); // before the button goes, so that the focus is never lost
    button.remove();
    onWhole();
  });
  return [node, button];
}

/**
 * The `id` of the link of a row: the way back to it from its answer.
 * @param {Pick<QuestionLine, "shop_id" | "question_id">} line
 */
export function nameRow({ shop_id, question_id }) {
  return `answer-${shop_id}-${question_id}`;
}

/**
 * What the squares mean. "Not graded" is there only when a row has its square.
 * @param {Data["words"]} words
 * @param {Pick<Row, "result">[]} rows
 */
export function drawLegend(words, rows) {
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
 * @param {Way} way
 */
function drawRow(row, { id, href, isOpen }) {
  const { link, question } = drawQuestion(row, { id, href, isOpen });
  /** @type {Record<string, (string | Node)[]>} */
  const cells = {
    result: [drawSign(row)],
    question,
    shop: [row.shop],
    kind: [row.kind],
    removed: row.removed === 0 ? [] : [String(row.removed)],
    wait: row.wait === null ? [] : [row.wait],
  };
  const drawn = COLUMNS.map((name) => el("td", { role: "cell", class: `of-${name}` }, ...cells[name]));
  return followRow(el("tr", { role: "row" }, ...drawn), link);
}

/**
 * The question of a row: the link to its answer, then how many messages follow the first one.
 * @param {Pick<Row, "question" | "language" | "more">} row
 * @param {Way} way
 */
export function drawQuestion({ question, language, more }, { id, href, isOpen }) {
  const link = el("a", { id, href, ...(isOpen ? { "aria-current": "true" } : {}) });
  link.append(el("span", { lang: language }, question));
  return { link, question: [link, ...(more === null ? [] : [" ", el("span", { class: "quiet" }, more)])] };
}

/**
 * A click anywhere on a row follows its link, but for one that ends a selection of its text.
 * @param {HTMLElement} node
 * @param {HTMLElement} link
 */
export function followRow(node, link) {
  node.addEventListener("click", ({ target }) => {
    if (target instanceof Node && link.contains(target)) return;
    if (getSelection()?.isCollapsed !== false) link.click();
  });
  return node;
}

/**
 * Keeps the height of what stays at the top, for the styles: the heads stay under the legend, whose words can take
 * several lines, and a row that gets the focus stops under both.
 * @param {HTMLElement} node
 * @param {Record<string, Element>} parts
 */
export function keepHeights(node, parts) {
  const observer = new ResizeObserver(() => {
    for (const [name, part] of Object.entries(parts)) {
      node.style.setProperty(name, `${part.getBoundingClientRect().height}px`);
    }
  });
  for (const part of Object.values(parts)) observer.observe(part);
}
