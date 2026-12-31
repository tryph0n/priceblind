/* The words of what each effort costs, side by side: a row for each model in each round. A round, its
 * repeat and a round of another program are compared in the same way.
 */

import { weigh } from "../calc/compare.js";
import { compareCosts, listCostSides } from "../calc/costs.js";
import { NOT_SET, readEffort } from "../calc/efforts.js";
import { fillForm, writeCount, writeFigure } from "../calc/figure.js";
import { findLabel, findMeasure, isRepeat, MODEL, ROUND } from "../calc/view.js";
import { say } from "../parts/words.js";
import { hasSameGraders, introduce, listGivers } from "./cost-notes.js";
import { nameEffort } from "./effort.js";
import { describeDay, namePlace } from "./rounds.js";

/** @typedef {import("../calc/costs.js").CostRow} CostRow */
/** @typedef {import("../calc/costs.js").Costs} Costs */
/** @typedef {import("../calc/figure.js").Figure} Figure */
/** @typedef {import("../calc/sides.js").Side} Side */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Measure} Measure */
/** @typedef {import("../data/load.js").Source} Source */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/chart.js").LineChange} LineChange */
/** @typedef {import("../state/state.js").State} State */

/** What a cell says: its figure, and what limits it. @typedef {{ figure: string, notes: string[], isNone?: boolean }} Told */
/** @typedef {{ side: Side, name: string, notes: string[], cells: Told[] }} ToldRow */

/** @typedef {{ title: string, notes: string[], heads: string[], rows: ToldRow[] }} ToldCosts */

/** The decimals of an amount from one dollar up, which "$12.000" would make twelve thousand for some readers. */
const MONEY_DECIMALS = 2;

/**
 * The words of the table. null: the filters keep one round of one model, so there is nothing to compare.
 * @param {Opened} opened
 * @param {ChartView} chartView of the rounds
 * @param {LineChange[]} changes
 * @returns {ToldCosts | null}
 */
export function describeCosts(opened, { view }, changes) {
  const { data } = opened;
  const { words } = data;
  const { sides, left_out } = listCostSides(opened, view.filters);
  if (sides.length < 2) return null;
  const costs = compareCosts(opened, sides, view.filters);
  const isOfEfforts = new Set(sides.map(({ model, round }) => readEffort(data, model, round).effort)).size > 1;
  const title = say(words, isOfEfforts ? "costs.title_efforts" : "costs.title");
  if (costs.questions === 0) return { title, notes: [say(words, "costs.no_question")], heads: [], rows: [] };
  const [right, wait] = ["right", "wait"].map((key) => findMeasure(data, key));
  const cost = findPrecision(
    data,
    costs.rows.map((row) => row.cost.value),
  );
  const bill = findPrecision(
    data,
    costs.rows.map((row) => row.bill.dollars),
  );
  const heads = [
    say(words, isOfEfforts ? "costs.effort" : "costs.of_round"),
    say(words, "costs.against"),
    say(words, "costs.bill"),
    ...[cost, right, wait].map(({ label }) => label),
  ];
  const rows = costs.rows.map((row) => ({
    side: row.side,
    ...nameSide(data, row.side, changes, isOfEfforts),
    cells: [
      describeWeighed(data, costs, row),
      describeBill(data, bill, row),
      describeCost(data, cost, row, costs),
      describeRight(data, right, row, listGivers(data, costs.rows)),
      describeAmount(data, wait, row.wait, costs.questions),
    ],
  }));
  return { title, notes: introduce(data, costs, view.filters[MODEL] ?? [], left_out), heads, rows };
}

/**
 * The measure of the costs, with as many decimals as its lowest figure needs for three digits: a run can cost less than
 * one cent. All the figures of a column under one dollar have the same number of them: `writeAmount`.
 * @param {Data} data
 * @param {(number | null)[]} dollars
 */
function findPrecision(data, dollars) {
  const measure = findMeasure(data, "cost");
  const paid = dollars.flatMap((one) => (one ? [one] : []));
  const digits = paid.length > 0 ? 2 - Math.floor(Math.log10(Math.min(...paid))) : 0;
  return { ...measure, decimals: Math.max(measure.decimals, digits) };
}

/**
 * The effort, or the round when all have the same one. Then what tells the row from the others: its round, its day, and
 * what else changed, because the effort is then not the only cause. A repeat asks the same thing again.
 * @param {Data} data
 * @param {Side} side
 * @param {LineChange[]} changes
 * @param {boolean} isOfEfforts
 */
function nameSide(data, { model, round }, changes, isOfEfforts) {
  const { words } = data;
  const day = describeDay(data, round, [model]);
  const held = readEffort(data, model, round);
  const change = isRepeat(data, round) ? undefined : changes.find((one) => one.model === model && one.at === round);
  const changed = (change?.words ?? []).map((word) => say(words, `explore.change_${word}`)).join(", ");
  const since = change && changed !== "" ? { place: namePlace(data, ROUND, change.since), changes: changed } : null;
  const rest = since ? [say(words, "explore.since", since)] : [];
  if (isOfEfforts) {
    const place = say(words, "costs.place", { place: namePlace(data, ROUND, round), day });
    return { name: nameEffort(data, held), notes: [place, ...rest] };
  }
  const effort = say(words, "costs.same_effort", { effort: nameEffort(data, held).toLowerCase() });
  const name = say(words, "costs.name_round", { number: findLabel(data, ROUND, round) });
  return { name, notes: [day, ...(held.effort === NOT_SET ? [] : [effort]), ...rest] };
}

/**
 * What the round cost. A try with no known cost makes the sum too low, so there is none.
 * @param {Data} data
 * @param {Measure} measure with its decimals
 * @param {CostRow} row
 * @returns {Told}
 */
function describeBill({ words }, measure, { bill }) {
  const count = (/** @type {"unknown" | "partial"} */ key) =>
    bill[key] === 0 ? [] : [say(words, bill[key] === 1 ? `costs.${key}_one` : `costs.${key}`, { number: bill[key] })];
  if (bill.dollars === null) return { figure: say(words, "costs.not_known"), notes: count("unknown"), isNone: true };
  const cost = writeAmount(measure, bill.dollars);
  const figure = bill.partial > 0 ? say(words, "costs.at_least", { cost }) : cost;
  return { figure, notes: count("partial") };
}

/**
 * @param {Data} data
 * @param {Measure} measure
 * @param {Figure} figure an amount
 * @param {number} questions
 * @returns {Told}
 */
function describeAmount({ words }, measure, { value, total }, questions) {
  if (value === null) return { figure: say(words, "costs.not_known"), notes: [], isNone: true };
  const notes = total < questions ? [say(words, "costs.of_questions", { total, questions })] : [];
  return { figure: writeAmount(measure, value), notes };
}

/**
 * @param {Data} data
 * @param {Measure} measure
 * @param {CostRow} row
 * @param {Costs} costs
 * @returns {Told}
 */
function describeCost(data, measure, { hasCost, cost }, { compared, questions }) {
  if (hasCost && compared === 0) return { figure: say(data.words, "costs.not_compared"), notes: [], isNone: true };
  return describeAmount(data, measure, cost, questions);
}

/**
 * "$0.0120", or "$12.00" and "$1,200.00" in the same column: from one dollar up, cents are enough.
 * @param {Measure} measure
 * @param {number} value
 */
function writeAmount(measure, value) {
  const isLarge = Number(value.toFixed(measure.decimals)) >= 1;
  const decimals = isLarge ? Math.min(measure.decimals, MONEY_DECIMALS) : measure.decimals;
  const digits = { minimumFractionDigits: decimals, maximumFractionDigits: decimals };
  return fillForm(measure, value.toLocaleString("en", digits));
}

/**
 * @param {Data} data
 * @param {Measure} measure
 * @param {CostRow} row
 * @param {Source[]} givers of all the rows. When their graders are the same, the introduction names them
 * @returns {Told}
 */
function describeRight(data, measure, { right, failed, source }, givers) {
  const { words, limits } = data;
  const written = writeFigure(measure, limits, right);
  if (written === null) return { figure: say(words, "costs.none_graded"), notes: [], isNone: true };
  const count = writeCount(right);
  const giver = hasSameGraders(givers) ? undefined : givers.find(({ key }) => key === source);
  return {
    figure: written,
    notes: [
      ...(count === written ? [] : [count]),
      ...(right.left_out > 0 ? [say(words, "costs.not_graded", { number: right.left_out })] : []),
      ...(failed > 0 ? [say(words, "costs.failed", { number: failed })] : []),
      ...(giver ? [say(words, `costs.by_${giver.graded_by}`, { grader: String(giver.grader) })] : []),
    ],
  };
}

/**
 * How many times the cost and on which questions, when not on all of them. Then for how many more right answers.
 * @param {Data} data
 * @param {Costs} costs
 * @param {CostRow} row
 * @returns {Told}
 */
function describeWeighed(data, { questions, compared, rows }, { weighed, hasCost }) {
  const { words } = data;
  if (!hasCost) return { figure: say(words, "costs.not_known"), notes: [], isNone: true };
  if (compared === 0) {
    return { figure: say(words, "costs.not_compared"), notes: [say(words, "costs.none_known")], isNone: true };
  }
  if (weighed === null) {
    const isOfAll = rows.every((row) => row.hasCost);
    return { figure: say(words, isOfAll ? "costs.cheapest" : "costs.cheapest_known"), notes: [] };
  }
  const word = compared === 1 ? "costs.on_known_one" : "costs.on_known";
  const known = compared < questions ? [say(words, word, { number: compared })] : [];
  return { figure: writeTimes(words, weighed.times), notes: [...known, compareRight(data, weighed)] };
}

/**
 * @param {Data["words"]} words
 * @param {number | null} times
 */
function writeTimes(words, times) {
  if (times === null) return say(words, "costs.dearer");
  const written = times < 9.95 ? times.toFixed(1) : Math.round(times).toLocaleString("en");
  return written === "1.0" ? say(words, "costs.same_cost") : say(words, "costs.times", { times: written });
}

/**
 * @param {Data} data
 * @param {import("../calc/costs.js").Weighed} weighed
 */
function compareRight({ words, limits }, { graded, better, worse }) {
  if (graded === null || better === null || worse === null) return say(words, "costs.other_way");
  if (graded === 0) return say(words, "costs.none_on_both");
  if (better === worse) return say(words, "costs.as_many", { graded });
  const isLuck = weigh(better, worse, limits.luck).result === "cannot tell";
  const word = `${better > worse ? "better" : "worse"}${isLuck ? "_by_chance" : ""}`;
  return say(words, `costs.${word}`, { number: Math.abs(better - worse), graded });
}
