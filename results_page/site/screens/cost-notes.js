/* What the table of the costs counts, and what limits it, in the sentences before it. */

import { findFilter, findLabel, MODEL, ROUND } from "../calc/view.js";
import { nameQuestions } from "../parts/question-set.js";
import { describeGraders } from "../parts/who-graded.js";
import { say } from "../parts/words.js";
import { namePlaces } from "./rounds.js";

/** @typedef {import("../calc/costs.js").CostRow} CostRow */
/** @typedef {import("../calc/costs.js").Costs} Costs */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Source} Source */

/**
 * What the figures count, how few they are, and who graded.
 * @param {Data} data
 * @param {Costs} costs
 * @param {string[]} models the ticked ones
 * @param {number} left_out
 */
export function introduce(data, { questions, compared, series, hasMoreSeries, rows }, models, left_out) {
  const { words, limits } = data;
  const isOne = questions === 1;
  const isCostMissing = compared < questions && rows.some(({ hasCost }) => hasCost);
  return [
    say(words, isOne ? "costs.same_question" : "costs.same_questions", { questions: nameQuestions(words, questions) }),
    ...(questions < limits.few ? [say(words, "costs.few")] : []),
    ...(series > 1 ? [say(words, "costs.all_series", { series })] : []),
    ...(hasMoreSeries ? [say(words, series === 1 ? "costs.first_time" : "costs.first_times", { series })] : []),
    ...(rows.some(({ bill }) => bill.again) ? [say(words, "costs.second_tries")] : []),
    ...(isCostMissing ? [say(words, "costs.on_same_costs")] : []),
    ...nameGraders(data, rows),
    ...nameMissing(data, rows, models),
    ...(left_out === 1 ? [say(words, "costs.left_out_one")] : []),
    ...(left_out > 1 ? [say(words, "costs.left_out", { number: left_out })] : []),
  ];
}

/**
 * The ticked models that have fewer rows, and in which rounds of the table they have none.
 * @param {Data} data
 * @param {CostRow[]} rows
 * @param {string[]} models
 */
function nameMissing(data, rows, models) {
  const all = findFilter(data, ROUND).values.map(({ key }) => key);
  const shown = all.filter((key) => rows.some(({ side }) => side.round === key));
  return models.flatMap((model) => {
    const missing = shown.filter((key) => !rows.some(({ side }) => side.model === model && side.round === key));
    if (missing.length === 0) return [];
    const places = namePlaces(data, ROUND, all, missing);
    return [say(data.words, "costs.no_row", { model: findLabel(data, MODEL, model), places })];
  });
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
export function listGivers(data, rows) {
  return data.sources.filter(({ key }) => rows.some(({ source }) => source === key));
}

/** @param {Source[]} givers */
export function hasSameGraders(givers) {
  return new Set(givers.map(({ graded_by, grader }) => `${graded_by} ${grader}`)).size <= 1;
}
