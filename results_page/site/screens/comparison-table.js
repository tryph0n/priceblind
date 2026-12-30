/* The questions of a comparison, group by group: those that moved first, and those that nobody can compare last. */

import { GROUPS } from "../calc/compare.js";
import { findGrade, listUnread } from "../calc/lines.js";
import { breakAfterSlashes, el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { openAnswer } from "./answer.js";
import { drawSign } from "./answer-sign.js";
import { drawQuestion, followRow, keepHeights, nameRow } from "./answer-table.js";
import { describeRow } from "./answer-words.js";
import { nameGroup, nameNewFaults } from "./comparison-words.js";
import { drawLegend } from "./legend.js";

/** @typedef {import("../calc/compare.js").Comparison} Comparison */
/** @typedef {import("../calc/compare.js").Group} Group */
/** @typedef {import("../calc/compare.js").Row} Row */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("./answer-words.js").Row} Described */
/** @typedef {import("./comparison.js").NamedSide} NamedSide */
/** @typedef {import("./comparison.js").Sides} Sides */

/** The `id` of the list: the focus goes there when the row of a closed answer is gone. */
export const LIST = "compared-list";

/** The columns before those of the two sides. */
const COLUMNS = ["question", "shop", "kind"];

/** How many rows of a group come first. */
const FIRST = 5;

/** The groups whose rows are all shown, for one address of the list, so that Back and a new drawing keep them. */
const whole = { address: "", groups: /** @type {Set<Group>} */ (new Set()) };

/**
 * @param {Opened} opened
 * @param {Comparison} found
 * @param {Sides} sides
 * @param {{ state: State, open: Row | null }} page open: the row of the open answer
 */
export function drawGroups(opened, found, sides, { state, open }) {
  const { data } = opened;
  const { words } = data;
  const address = write(data, openAnswer(state, null));
  if (whole.address !== address) Object.assign(whole, { address, groups: new Set() });
  const columns = [sides.against, sides.first];
  const rows = new Map(found.rows.map((row) => [row, columns.map((side) => describe(opened, row, side))]));
  const draw = (/** @type {Row} */ row) => {
    const line = row[sides.first.place] ?? row[sides.against.place];
    if (line === null) throw new Error("A row of a comparison has no side");
    const way = { id: nameRow(line), href: write(data, openAnswer(state, line)), isOpen: row === open };
    return drawRow(words, columns, rows.get(row) ?? [], way);
  };
  const bodies = GROUPS.flatMap((group) => {
    const own = found.rows.filter((row) => row.group === group);
    if (own.length === 0) return [];
    if (open && own.indexOf(open) >= countFirst(group)) whole.groups.add(group);
    const faults = own.filter((row) => row.has_new_fault).length;
    const red = faults > 0 ? [" ", el("span", { class: "new-fault" }, nameNewFaults(words, faults, sides))] : [];
    const title = [el("span", {}, nameGroup(data, group, { number: own.length, sides, found })), ...red];
    return [drawGroup(words, group, title, own, draw)];
  });
  const legend = drawLegend(
    words,
    [...rows.values()].flat().some((row) => row?.result === null),
  );
  const heads = el("thead", { role: "rowgroup" }, drawHeads(words, columns));
  const table = el("table", { role: "table", "aria-label": say(words, "comparison.list") }, heads, ...bodies);
  const node = el("div", { class: "answer-list" }, legend, table);
  keepHeights(node, { "--legend": legend, "--heads": heads });
  return el(
    "section",
    { id: LIST, class: "compared", tabindex: "-1", "aria-label": say(words, "comparison.list") },
    node,
  );
}

/**
 * How many rows of a group are there before a click. The ones that are the same are all behind their button.
 * @param {Group} group
 */
function countFirst(group) {
  return group === "same" ? 0 : FIRST;
}

/**
 * The head of a group, its first rows, and the button for the others.
 * @param {Opened["data"]["words"]} words
 * @param {Group} group
 * @param {(Node | string)[]} title
 * @param {Row[]} rows
 * @param {(row: Row) => HTMLElement} draw
 */
function drawGroup(words, group, title, rows, draw) {
  const body = el("tbody", { role: "rowgroup" }, drawWide("th", title));
  const first = countFirst(group);
  if (whole.groups.has(group) || rows.length <= first) {
    body.append(...rows.map(draw));
    return body;
  }
  const number = rows.length - first;
  const word = `${group === "same" ? "show_same" : "show_others"}${number === 1 ? "_one" : ""}`;
  const button = el("button", { type: "button", class: "show-others" }, say(words, `comparison.${word}`, { number }));
  const last = drawWide("td", [button]);
  button.addEventListener("click", () => {
    whole.groups.add(group);
    const added = rows.slice(first).map(draw);
    last.before(...added);
    added[0].querySelector("a")?.focus(); // before the button goes, so that the focus is never lost
    last.remove();
  });
  body.append(...rows.slice(0, first).map(draw), last);
  return body;
}

/**
 * A row of one cell: the head of a group, or its button.
 * @param {"th" | "td"} tag
 * @param {(Node | string)[]} content
 */
function drawWide(tag, content) {
  const cell = { role: tag === "th" ? "rowheader" : "cell", colspan: String(COLUMNS.length + 2) };
  return el("tr", { role: "row", class: "wide" }, el(tag, cell, ...content));
}

/**
 * @param {Opened["data"]["words"]} words
 * @param {NamedSide[]} columns
 */
function drawHeads(words, columns) {
  const head = (/** @type {string} */ name, /** @type {(string | Node)[]} */ content) =>
    el("th", { role: "columnheader", scope: "col", class: `of-${name}` }, ...content);
  return el(
    "tr",
    { role: "row" },
    ...COLUMNS.map((name) => head(name, [say(words, `answers.head_${name}`)])),
    ...columns.map(({ name }) => head("side", breakAfterSlashes(name))),
  );
}

/**
 * One row. The name of the side is in its cell too, for a phone, which shows no head.
 * @param {Opened["data"]["words"]} words
 * @param {NamedSide[]} columns
 * @param {(Described | null)[]} described what each side says
 * @param {import("./answer-table.js").Way} way
 */
function drawRow(words, columns, described, way) {
  const asked = described[1] ?? described[0]; // the first side names the question, as the panel does
  if (!asked) throw new Error("A row of a comparison has no side");
  const { link, question } = drawQuestion(asked, way);
  const cell = (/** @type {string} */ name, /** @type {(string | Node)[]} */ content) =>
    el("td", { role: "cell", class: `of-${name}` }, ...content);
  const signs = columns.map(({ name }, index) => {
    const one = described[index];
    const sign = one ? drawSign(one) : el("span", { class: "quiet" }, say(words, "comparison.not_asked"));
    return cell("side", [el("span", { class: "whose" }, ...breakAfterSlashes(name)), sign]);
  });
  const node = el(
    "tr",
    { role: "row" },
    cell("question", question),
    cell("shop", [asked.shop]),
    cell("kind", [asked.kind]),
    ...signs,
  );
  return followRow(node, link);
}

/**
 * What a side says of a question. null: nobody asked it there.
 *
 * A try that nobody read can hide a fault. The row says it beside "in 1 of 2 tries", which would else tell that the
 * other try has none, on a question right on both sides, which counts as the same, and after a first try that says
 * nothing of the others, such as an answer that never came.
 * @param {Opened} opened
 * @param {Row} row
 * @param {NamedSide} side
 * @returns {Described | null}
 */
function describe(opened, row, { place, source }) {
  const line = row[place];
  if (line === null) return null;
  const said = describeRow(opened, line, source);
  const unread = listUnread(opened, line, source);
  const isRight = row.group === "same" && line.result === "right";
  const isHidden = said.note === null && unread.some(({ index }) => index !== line.index);
  if (unread.length === 0 || (!isRight && said.tries === null && !isHidden)) return said;
  const hasNoGrade = unread.some((answer) => findGrade(answer, source) === undefined);
  return {
    ...said,
    note: say(opened.data.words, hasNoGrade ? "comparison.tries_not_read" : "answers.tries_not_checked"),
  };
}
