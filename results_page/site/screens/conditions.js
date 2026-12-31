/* The conditions of a side, or of two beside each other: all that can change a result, but for the model itself. */

import { CONDITIONS, readCatalogue, readConditions, readGrader, sortConditions } from "../calc/conditions.js";
import { splitEffort } from "../calc/efforts.js";
import { SETTINGS } from "../calc/repeats.js";
import { findFilter, findLabel, MODEL, ROUND } from "../calc/view.js";
import { breakAfterSlashes, el, loadInHead } from "../parts/dom.js";
import { nameQuestions } from "../parts/question-set.js";
import { describeGrader } from "../parts/who-graded.js";
import { joinWords, say } from "../parts/words.js";
import { nameEffort } from "./effort.js";
import { namePlace, sayRepeat } from "./rounds.js";
import { nameSide } from "./view-name.js";

/** @typedef {import("../calc/conditions.js").Condition} Condition */
/** @typedef {import("../calc/conditions.js").ReadSide} ReadSide */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {Record<Condition, string[]>} Read */

// The comparison and the open answer both load this module, so the styles come with it.
const STYLES = new URL("../styles/conditions.css", import.meta.url).href;
await loadInHead(el("link", { rel: "stylesheet", href: STYLES }));

/** How much of a hash is written, as in the labels of data.json. */
const SHOWN = 7;

/** The conditions whose name has an "and", so that a list of several reads well. */
const IN_LIST = new Set(["catalogue"]);

/** The conditions that have the words of a filter: its values are the same ones. */
const FILTERS = { options: "options", program: "program" };

/**
 * The words for a condition with no value, when they are not the usual ones: what `empty` says in benchmarks/schema.toml.
 * @type {Partial<Record<Condition, string>>}
 */
const NONE = { timeout: "no_timeout", serving: "no_serving", graders: "no_grade", rule: "no_rule" };

/**
 * What is not the same between two sides, in one line. The same settings never say that nothing changed: the provider
 * alone knows what it runs behind the name of a model. For a pinned name, the page says what the provider writes of it.
 * @param {Opened} opened
 * @param {[ReadSide, ReadSide]} sides
 */
export function describeDifference(opened, sides) {
  const { words } = opened.data;
  const [one, other] = sides.map((side) => readConditions(opened, side));
  const { differ } = sortConditions(one, other);
  const isSame = sides[0].model === sides[1].model && !SETTINGS.some((name) => differ.includes(name));
  const hasOtherEffort = differ.includes("effort");
  const others = differ.filter((name) => name !== "effort");
  const names = others.map((name) =>
    say(words, `conditions.${name}${IN_LIST.has(name) ? "_in_list" : ""}`).toLowerCase(),
  );
  const repeats = new Set(sides.flatMap(({ model, round }) => sayRepeat(opened.data, round, [model])));
  const settings = sides.every((side) => isPinned(opened, side)) ? "same_settings_pinned" : "same_settings";
  return [
    ...repeats,
    ...(isSame ? [say(words, `conditions.${settings}`)] : []),
    ...(hasOtherEffort ? describeEfforts(opened.data, sides, [one, other], names.length === 0) : []),
    ...(names.length > 0
      ? [say(words, `conditions.${hasOtherEffort ? "also" : "what"}_differs`, { conditions: joinWords(names) })]
      : []),
  ].join(" ");
}

/**
 * The effort of each side, when it is not the same: "medium for round 2 and high for round 3".
 * @param {Opened["data"]} data
 * @param {ReadSide[]} sides
 * @param {Read[]} reads
 * @param {boolean} isOnly nothing else is different
 */
function describeEfforts(data, sides, reads, isOnly) {
  const { words } = data;
  const isOneModel = sides[0].model === sides[1].model;
  const efforts = sides.map((side, index) => {
    const effort = reads[index].effort.map((held) => nameEffort(data, splitEffort(held)).toLowerCase());
    const name = isOneModel ? namePlace(data, ROUND, side.round) : nameSide(data, side);
    return say(words, "conditions.effort_for", { effort: joinWords(effort), side: name });
  });
  const said = say(words, "conditions.effort_differs", { efforts: joinWords(efforts) });
  return isOnly ? [said, say(words, "conditions.only_effort_differs")] : [said];
}

/**
 * Whether the provider writes that the name of the model always gives the same version. One run without it is enough
 * for no: the page does not promise what a run did not note.
 * @param {Opened} opened
 * @param {ReadSide} side
 */
function isPinned({ runs }, { model, round, shops = [] }) {
  return runs
    .filter((run) => run.model_id === model && run.round === round)
    .filter(({ shop_id }) => shops.length === 0 || shops.includes(shop_id))
    .every((run) => run.model_pinned);
}

/**
 * The table of the conditions, closed until the visitor asks for it. With two sides, the rows that differ come first.
 * @param {Opened} opened
 * @param {ReadSide[]} sides one or two, in the order of the columns
 */
export function drawConditions(opened, sides) {
  const { words } = opened.data;
  const reads = sides.map((side) => readConditions(opened, side));
  const [one, other] = reads;
  const drawRows = (/** @type {Condition[]} */ names) => names.map((name) => drawRow(opened, name, reads));
  const head = (/** @type {string} */ text) => el("th", { scope: "col" }, ...breakAfterSlashes(text));
  const width = String(sides.length + 1);
  const drawPart = (/** @type {[string, Condition[]]} */ [name, names]) => {
    if (names.length === 0) return [];
    const title = el("th", { scope: "rowgroup", colspan: width }, say(words, `conditions.${name}`));
    return [el("tbody", {}, el("tr", {}, title), ...drawRows(names))];
  };
  const behind = sides.map((side) => say(words, `conditions.behind_${isPinned(opened, side) ? "pinned" : "unknown"}`));
  const isOne = new Set(behind).size === 1;
  const said = isOne
    ? [el("td", { colspan: String(sides.length) }, behind[0])]
    : behind.map((text) => el("td", {}, text));
  const last = el("tr", { class: "behind" }, el("th", { scope: "row" }, say(words, "conditions.behind")), ...said);
  const heads = [say(words, "conditions.condition"), ...sides.map((side) => nameSide(opened.data, side))];
  const table = el(
    "table",
    {},
    el("thead", {}, el("tr", {}, ...heads.map(head))),
    ...(other
      ? Object.entries(sortConditions(one, other)).flatMap(drawPart)
      : [el("tbody", {}, ...drawRows([...CONDITIONS]))]),
    el("tbody", {}, last),
  );
  const name = say(words, other ? "conditions.open" : "conditions.open_round");
  return el("details", { class: "conditions" }, el("summary", {}, name), table);
}

/**
 * One condition, and what each side has for it.
 * @param {Opened} opened
 * @param {Condition} name
 * @param {Read[]} reads
 */
function drawRow(opened, name, reads) {
  const { words } = opened.data;
  const cells = reads.map((read, index) => {
    const written = writeValues(opened, name, read, reads[1 - index]);
    return el("td", {}, ...written.map((text) => el("p", {}, ...breakAfterSlashes(text))));
  });
  return el("tr", {}, el("th", { scope: "row" }, say(words, `conditions.${name}`)), ...cells);
}

/**
 * @param {Opened} opened
 * @param {Condition} name
 * @param {Read} read
 * @param {Read | undefined} other that of the other side, when there is one
 * @returns {string[]}
 */
function writeValues({ data }, name, read, other) {
  const { words } = data;
  const values = read[name];
  if (name === "questions") return [countQuestions(words, values, other?.questions)];
  if (values.length === 0) return [say(words, `conditions.${NONE[name] ?? "none"}`)];
  if (name === "graders") {
    const models = findFilter(data, MODEL).values.map(({ key }) => key);
    return values.map((value) => describeGrader(words, readGrader(value), models));
  }
  if (name === "effort") return values.map((value) => nameEffort(data, splitEffort(value)));
  if (name === "api") return values.map((api) => say(words, `conditions.api_${api}`));
  if (name === "timeout") return values.map((number) => say(words, "conditions.seconds", { number }));
  if (name === "rule") return values.map((hash) => hash.slice(0, SHOWN));
  if (name === "catalogue") {
    const catalogues = values.map((value) => readCatalogue(data, value));
    return catalogues.map(({ shop, hash }) =>
      say(words, "conditions.of_shop", { shop, catalogue: hash.slice(0, SHOWN) }),
    );
  }
  if (name === "options" || name === "program") return values.map((value) => findLabel(data, FILTERS[name], value));
  return values;
}

/**
 * How many questions a side was asked, and how many of them the other one was not asked in the same words.
 * @param {Opened["data"]["words"]} words
 * @param {string[]} own
 * @param {string[]} [others]
 */
function countQuestions(words, own, others = own) {
  const questions = nameQuestions(words, own.length);
  const number = own.filter((one) => !others.includes(one)).length;
  return number === 0 ? questions : say(words, "conditions.only_here", { questions, number });
}
