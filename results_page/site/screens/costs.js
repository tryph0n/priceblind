/* The words of what each effort costs, side by side: a row for each model in each round. A round, its
 * repeat and a round of another program are compared in the same way.
 */

import { weigh } from "../calc/compare.js";
import { compareCosts, listCostSides } from "../calc/costs.js";
import { NOT_SET, readEffort } from "../calc/efforts.js";
import { fillForm, writeCount, writeFigure } from "../calc/figure.js";
import { findFilter, findLabel, findMeasure, isRepeat, MODEL, ROUND } from "../calc/view.js";
import { nameQuestions } from "../parts/question-set.js";
import { describeGraders } from "../parts/who-graded.js";
import { say } from "../parts/words.js";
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
      describeWeighed(data, row),
      describeBill(data, bill, row),
      describeAmount(data, cost, row.cost, costs.questions),
      describeRight(data, right, row, listGivers(data, costs.rows)),
      describeAmount(data, wait, row.wait, costs.questions),
    ],
  }));
  return { title, notes: introduce(data, costs, left_out), heads, rows };
}

/**
 * The measure of the costs, with as many decimals as its lowest figure needs for three digits: a run can cost less than
 * one cent. All the figures of a column have the same number of them.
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
 * What the figures count, how few they are, and who graded.
 * @param {Data} data
 * @param {Costs} costs
 * @param {number} left_out
 */
function introduce(data, { questions, series, hasMoreSeries, rows }, left_out) {
  const { words, limits } = data;
  const isOne = questions === 1;
  return [
    say(words, isOne ? "costs.same_question" : "costs.same_questions", { questions: nameQuestions(words, questions) }),
    ...(questions < limits.few ? [say(words, "costs.few")] : []),
    ...(hasMoreSeries ? [say(words, series === 1 ? "costs.first_time" : "costs.first_times", { series })] : []),
    ...(rows.some(({ bill }) => bill.again) ? [say(words, "costs.second_tries")] : []),
    ...nameGraders(data, rows),
    ...(left_out === 1 ? [say(words, "costs.left_out_one")] : []),
    ...(left_out > 1 ? [say(words, "costs.left_out", { number: left_out })] : []),
  ];
}

/**
 * Who graded, when it is the same for all the rows. Else each row says its own. Two grading rules have no name that a
 * reader knows, so the sentence only says that they differ, and a row that cannot be compared says it too.
 * @param {Data} data
 * @param {CostRow[]} rows
 */
function nameGraders(data, rows) {
  const { words } = data;
  const givers = listGivers(data, rows);
  if (givers.length === 0) return [];
  if (!hasSameGraders(givers)) return [say(words, "costs.other_graders")];
  const add = (/** @type {"persons" | "total"} */ key) => rows.reduce((sum, { right }) => sum + Number(right[key]), 0);
  const read = { persons: add("persons"), total: add("total"), isOneEach: false };
  const models = findFilter(data, MODEL).values.map(({ key }) => key);
  const graders = describeGraders(words, givers[0], read, models);
  return [graders, ...(givers.length > 1 ? [say(words, "costs.other_rule")] : [])];
}

/**
 * The sources of the grades of the rows. A row without a grade has none and says so itself.
 * @param {Data} data
 * @param {CostRow[]} rows
 */
function listGivers(data, rows) {
  return data.sources.filter(({ key }) => rows.some(({ source }) => source === key));
}

/** @param {Source[]} givers */
function hasSameGraders(givers) {
  return new Set(givers.map(({ graded_by, grader }) => `${graded_by} ${grader}`)).size <= 1;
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
  const cost = fillForm(measure, bill.dollars.toFixed(measure.decimals));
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
function describeAmount({ words, limits }, measure, figure, questions) {
  const written = writeFigure(measure, limits, figure);
  if (written === null) return { figure: say(words, "costs.not_known"), notes: [], isNone: true };
  const { total, left_out } = figure;
  return { figure: written, notes: left_out > 0 ? [say(words, "costs.of_questions", { total, questions })] : [] };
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
 * How many times the cost, and for how many more right answers.
 * @param {Data} data
 * @param {CostRow} row
 * @returns {Told}
 */
function describeWeighed(data, { weighed, cost }) {
  const { words } = data;
  if (cost.value === null) return { figure: say(words, "costs.not_known"), notes: [], isNone: true };
  if (weighed === null) return { figure: say(words, "costs.cheapest"), notes: [] };
  return { figure: writeTimes(words, weighed.times), notes: [compareRight(data, weighed)] };
}

/**
 * @param {Data["words"]} words
 * @param {number | null} times
 */
function writeTimes(words, times) {
  if (times === null) return say(words, "costs.dearer");
  const written = times.toFixed(times < 10 ? 1 : 0);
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
