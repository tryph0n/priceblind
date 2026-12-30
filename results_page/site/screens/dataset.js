/* The tab Data: what the dataset is, its files and how to load them. It has no filter. */

import { DATASET } from "../data/load.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { describeSize } from "./frame.js";

/**
 * What only this tab reads of the data. `example.prints` is the table that the code prints.
 * @typedef {import("../data/load.js").Data & {
 *   dataset_commit: string | null,
 *   tables: { name: string, rows: number }[],
 *   example: { python: string, sql: string, grades: "final" | "provisional", prints: Record<string, string | number>[] },
 * }} Files
 */
/** @typedef {Files["words"]} Words */

const PROGRAM = "https://github.com/tryph0n/priceblind";
/** The links of the left part: the name of its word, and its address. */
const LINKS = {
  open: DATASET,
  columns: `${PROGRAM}/blob/main/benchmarks/schema.toml`,
  records: "viewer/index.html",
  rule: `${PROGRAM}/blob/main/benchmarks/grading_rule.md`,
  code: `${PROGRAM}/tree/main/benchmarks`,
};
/** The columns that join a file to another. */
const JOINS = { runs: ["run_id"], answers: ["run_id"], grades: ["screen_sha256", "question_key"] };

/** @type {import("./frame.js").Screen} */
export const dataset = {
  name: "data",
  title: "dataset.title",
  draw: (data) => {
    const files = /** @type {Files} */ (data);
    return [
      el(
        "div",
        { class: "dataset" },
        drawColumn(files),
        el("div", { class: "files" }, drawFiles(files), drawExample(files)),
      ),
    ];
  },
};

/**
 * What the dataset is, with its links, its version and its licence.
 * @param {Files} data
 */
function drawColumn(data) {
  const { words, dataset_commit: commit } = data;
  return el(
    "section",
    { class: "of-dataset" },
    el("h1", {}, say(words, "dataset.title")),
    el("p", { class: "lead" }, say(words, "dataset.lead")),
    el("p", { class: "count" }, describeSize(data)),
    el("p", {}, say(words, "dataset.name")),
    el("ul", { class: "links" }, ...Object.entries(LINKS).map(([name, to]) => el("li", {}, link(words, name, to)))),
    el("p", { class: "count" }, say(words, "dataset.new_tab")),
    el("h2", {}, say(words, "dataset.version")),
    el(
      "p",
      {},
      commit
        ? link(words, "commit", atCommit("tree", commit), { commit: commit.slice(0, 7) })
        : say(words, "dataset.local"),
    ),
    el("h2", {}, say(words, "dataset.licence")),
    el("p", {}, say(words, "dataset.licence_covers")),
    el("p", {}, say(words, "dataset.licence_not")),
    el("p", {}, link(words, "licence_text", `${atCommit("blob", commit ?? "main")}/LICENSE.md`)),
    el("h2", {}, say(words, "dataset.credit")),
    el("p", {}, say(words, "dataset.credit_to")),
    el("h2", {}, say(words, "dataset.cite")),
    commit
      ? el(
          "p",
          { class: "reference" },
          say(words, "dataset.reference", { commit: commit.slice(0, 7), address: atCommit("tree", commit) }),
        )
      : el("p", {}, say(words, "dataset.no_reference")),
  );
}

/**
 * @param {"tree" | "blob"} kind a folder or a file
 * @param {string} version
 */
function atCommit(kind, version) {
  return `${DATASET}/${kind}/${version}`;
}

/**
 * A link in a new tab. The page can be inside the page of its Space, and the sites of these links refuse to open there.
 * @param {Words} words
 * @param {string} name of its word
 * @param {string} address
 * @param {Record<string, string>} [values]
 */
function link(words, name, address, values) {
  return el("a", { href: address, target: "_blank" }, say(words, `dataset.${name}`, values));
}

/** @param {Files} data */
function drawFiles({ words, tables, dataset_commit: commit }) {
  const heads = ["file", "rows", "one_row", "joined_by"].map((name) => say(words, `dataset.${name}`));
  const lines = tables.map(({ name, rows }) => {
    const file = `${name}.parquet`;
    const joins = JOINS[/** @type {keyof typeof JOINS} */ (name)];
    return [
      commit ? el("a", { href: `${atCommit("blob", commit)}/tables/${file}`, target: "_blank" }, file) : file,
      rows,
      say(words, `dataset.row_of_${name}`),
      el("span", {}, ...drawColumns(joins), " ", say(words, `dataset.join_of_${name}`)),
    ];
  });
  return section(
    words,
    "files",
    el("p", {}, say(words, "dataset.warning")),
    drawTable(say(words, "dataset.files"), heads, lines),
  );
}

/**
 * A table in a frame of its own, which scrolls to the side when the window is narrow. A number goes to the right.
 * @param {string} label
 * @param {string[]} heads
 * @param {(string | number | Node)[][]} lines
 */
function drawTable(label, heads, lines) {
  const kind = (/** @type {number} */ column) =>
    /** @type {Record<string, string>} */ (typeof lines[0]?.[column] === "number" ? { class: "number" } : {});
  const table = el(
    "table",
    {},
    el("thead", {}, el("tr", {}, ...heads.map((head, column) => el("th", { scope: "col", ...kind(column) }, head)))),
    el(
      "tbody",
      {},
      ...lines.map((cells) =>
        el(
          "tr",
          {},
          ...cells.map((cell, column) =>
            el("td", kind(column), typeof cell === "number" ? cell.toLocaleString("en") : cell),
          ),
        ),
      ),
    ),
  );
  return el("div", { class: "wide", role: "region", "aria-label": label, tabindex: "0" }, table);
}

/**
 * The names of columns, as code: "screen_sha256, question_key".
 * @param {string[]} names
 */
function drawColumns(names) {
  return names.flatMap((name, index) => [index > 0 ? ", " : "", el("code", {}, name)]);
}

/** @param {Files} data */
function drawExample({ words, example, dataset_commit: commit }) {
  const code = el("code", {}, example.python);
  const choices = /** @type {const} */ (["python", "sql"]).map((language) => {
    const choice = el("input", { type: "radio", name: "language", ...(language === "python" ? { checked: "" } : {}) });
    choice.addEventListener("change", () => code.replaceChildren(example[language]));
    return el("label", {}, choice, " ", say(words, `dataset.${language}`));
  });
  const heads = Object.keys(example.prints[0] ?? {});
  const lines = example.prints.map((row) => Object.values(row));
  return el(
    "div",
    { class: "pair" },
    section(
      words,
      "load",
      el("p", {}, say(words, commit ? "dataset.needs" : "dataset.folder")),
      el("fieldset", {}, el("legend", {}, say(words, "dataset.language")), ...choices),
      el("pre", { class: "wide", role: "region", "aria-label": say(words, "dataset.load"), tabindex: "0" }, code),
    ),
    section(
      words,
      "prints",
      drawTable(say(words, "dataset.prints"), heads, lines),
      el("p", {}, say(words, `dataset.prints_${example.grades}`)),
    ),
  );
}

/**
 * A part of the tab under its title.
 * @param {Words} words
 * @param {string} name of the word of its title
 * @param {...Node} children
 */
function section(words, name, ...children) {
  return el("section", {}, el("h2", {}, say(words, `dataset.${name}`)), ...children);
}
