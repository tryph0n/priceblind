/* The tab Data: the files, the method and the limits, in one place. It has no filter. */

import { PROVISIONAL } from "../calc/cells.js";
import { describeLastRound } from "../calc/last-round.js";
import { formatDay } from "../calc/summary.js";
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
 *   left_out: { model_id: string, shop_id: string, started_at: string, reason: string }[],
 *   sources: { graded_by: string }[],
 *   rounds: { started_at: string }[],
 *   runs: { round: number }[],
 * }} Files
 */
/** @typedef {Files["words"]} Words */
/** @typedef {import("../data/load.js").Measure} Measure */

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
const METHOD = ["right", "not_known", "tries", "same", "range", "few"];
const LIMITS = ["two_ways", "danger", "chance", "same_name", "unchecked"];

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
        el(
          "div",
          { class: "files" },
          drawFiles(files),
          drawExample(files),
          el("div", { class: "pair of-texts" }, drawMethod(files), drawLimits(files)),
        ),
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
    el("p", { class: "count" }, say(words, "dataset.new_tab")),
    el("ul", { class: "links" }, ...Object.entries(LINKS).map(([name, to]) => el("li", {}, link(words, name, to)))),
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
          ...breakAfterSlashes(
            say(words, "dataset.reference", { commit: commit.slice(0, 7), address: atCommit("tree", commit) }),
          ),
        )
      : el("p", {}, say(words, "dataset.no_reference")),
  );
}

/**
 * A text whose addresses go to the next line after a "/". A copy of it has the same characters.
 * @param {string} text
 */
function breakAfterSlashes(text) {
  return text.split(/(?<=\/)/).flatMap((part) => [part, el("wbr")]);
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
    drawTable(say(words, "dataset.files"), heads, lines, "as-blocks"),
  );
}

/**
 * A table in a frame of its own, which scrolls to the side when it is narrow. A number goes to the right. With the
 * class "as-blocks", a narrow frame shows each line as a block. A browser may then no longer read a table in it, so the
 * roles say it: https://www.w3.org/TR/html-aria/#el-table
 * @param {string} label
 * @param {string[]} heads
 * @param {(string | number | Node)[][]} lines
 * @param {"" | "as-blocks"} look
 */
function drawTable(label, heads, lines, look = "") {
  const kind = (/** @type {number} */ column) =>
    /** @type {Record<string, string>} */ (typeof lines[0]?.[column] === "number" ? { class: "number" } : {});
  const table = el(
    "table",
    { role: "table" },
    el(
      "thead",
      { role: "rowgroup" },
      el(
        "tr",
        { role: "row" },
        ...heads.map((head, column) => el("th", { scope: "col", role: "columnheader", ...kind(column) }, head)),
      ),
    ),
    el(
      "tbody",
      { role: "rowgroup" },
      ...lines.map((cells) =>
        el(
          "tr",
          { role: "row" },
          ...cells.map((cell, column) =>
            el(
              "td",
              { role: "cell", "data-head": heads[column], ...kind(column) },
              typeof cell === "number" ? cell.toLocaleString("en") : cell,
            ),
          ),
        ),
      ),
    ),
  );
  return el("div", { class: `wide ${look}`, role: "region", "aria-label": label, tabindex: "0" }, table);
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
 * How each measure is worked out, from its entry in results_page/measures.py, then the rules that hold for all. The
 * measures that say the same share one entry.
 * @param {Files} data
 */
function drawMethod({ words, measures, limits }) {
  const isSame = (/** @type {Measure} */ one, /** @type {Measure} */ other) =>
    one.how === other.how && one.column === other.column;
  const firsts = measures.filter((one, index) => measures.findIndex((other) => isSame(one, other)) === index);
  const entries = firsts.flatMap((first) => {
    const { how, column, needs_grade } = first;
    const columns = needs_grade ? [`final_${column}`, `provisional_${column}`] : [column];
    return [
      ...measures.filter((one) => isSame(one, first)).map(({ label }) => el("dt", {}, label)),
      el("dd", {}, how),
      el("dd", { class: "reads" }, say(words, "dataset.reads"), " ", ...drawColumns(columns)),
    ];
  });
  const rules = METHOD.map((name) =>
    el("li", {}, say(words, `dataset.${name}`, { few: limits.few, fewest: limits.fewest })),
  );
  return section(words, "method", el("dl", {}, ...entries), el("ul", {}, ...rules));
}

/** @param {Files} data */
function drawLimits(data) {
  const { words, left_out } = data;
  const { questions, points, languages } = describeLastRound(data);
  const names = new Intl.DisplayNames("en", { type: "language" });
  const sentences = [
    ...describeGraders(data),
    say(words, "dataset.invented"),
    say(words, "dataset.precision", { questions, points }),
    ...LIMITS.map((name) => say(words, `dataset.${name}`)),
    say(words, "dataset.languages", {
      languages: new Intl.ListFormat("en-GB").format(languages.map((code) => names.of(code) ?? code)),
    }),
  ];
  const runs = left_out.map(({ model_id: model, shop_id: shop, started_at, reason }) =>
    say(words, "dataset.left_out_run", { model, shop, day: formatDay(started_at), reason }),
  );
  return section(
    words,
    "limits",
    el("ul", {}, ...sentences.map((sentence) => el("li", {}, sentence))),
    el("h3", {}, say(words, "dataset.left_out")),
    runs.length > 0
      ? el("ul", {}, ...runs.map((run) => el("li", {}, run)))
      : el("p", {}, say(words, "dataset.none_left_out")),
  );
}

/**
 * Who graded, as the filter "Who graded" names them, and what a provisional grade is when there is one.
 * @param {Files} data
 */
function describeGraders({ words, filters, sources }) {
  const graders = filters.find(({ column }) => column === "source")?.values.map(({ label }) => label) ?? [];
  if (graders.length === 0) return [say(words, "dataset.no_graders")];
  const isProvisional = sources.some(({ graded_by }) => graded_by === PROVISIONAL);
  return [
    say(words, "dataset.graders", { graders: graders.join("; ") }),
    ...(isProvisional ? [say(words, "dataset.provisional")] : []),
  ];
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
