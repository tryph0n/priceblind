/* Makes a state whole: each choice is in the data and goes with the others. A link and a click have the same rules. */

import { findFilter, leaveRepeats, MODEL, ROUND } from "../calc/view.js";
import { openRuns } from "../data/opened.js";
import { giveMarks, listShown, listValues } from "./lines.js";
import { listChartFilters, NOT_READING, TABS } from "./state.js";

/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("./state.js").State} State */

/** A choice that was left out: `word` is a name of results_page/words/address.py, and `values` fills its holes. */
/** @typedef {{ word: string, values: Record<string, string | number> }} Problem */
/** @typedef {(word: string, values?: Problem["values"]) => void} Tell */

/**
 * The same choices as a state, when nobody checked them yet: each text can be that of a stranger. So a text is only
 * compared with those of the data, and a sentence never holds it.
 * @typedef {Omit<State, "tab" | "measure" | "along" | "split_by"> & { tab: string, measure: string, along: string, split_by: string }} Wanted
 */

/**
 * The state with the choices that hold, and what was left out.
 * @param {Data} data
 * @param {Wanted} wanted
 * @returns {{ state: State, problems: Problem[] }}
 */
export function settle(data, wanted) {
  /** @type {Problem[]} */
  const problems = [];
  /** @type {Tell} */
  const tell = (word, values = {}) => problems.push({ word, values });

  const tab = pick(TABS, wanted.tab, "tab", tell);
  const isReading = tab !== "explore";
  const reading = isReading ? settleReading(data, wanted, tell) : NOT_READING;
  const filters = settleFilters(data, { ...wanted, tab }, tell);
  // The rounds that gave the set of questions say nothing of a round that is not one of them.
  if (reading.round !== null && filters[ROUND] && !filters[ROUND].includes(reading.round)) {
    if (wanted.round === null || wanted.round === reading.round) tell("other_rounds");
    delete filters[ROUND];
  }
  const chart_filters = isReading ? settleChartFilters(data, wanted, tell) : NOT_READING.chart_filters;
  const chart = settleChart(data, { ...wanted, filters: listChartFilters({ filters, chart_filters }) }, tell);
  const { model, round, series, against, answer } = wanted;
  const isOfAnswers = [model, round, series, against, answer].some((one) => one !== null);
  if (!isReading && (isOfAnswers || Object.keys(wanted.chart_filters).length > 0)) tell("choice");
  // After another fault, the lines are no longer those of the link: its marks go with them, and one sentence is enough.
  const isLost = (/** @type {string} */ line) => !Object.hasOwn(chart.marks, line);
  if (problems.length === 0 && Object.keys(wanted.marks).some(isLost)) tell("choice");
  const { numbers, all_questions } = wanted;
  return { state: { tab, numbers, all_questions, filters, ...chart, ...reading, chart_filters }, problems };
}

/**
 * The value when it is one of the known ones, else the first of them.
 * @template {string} T
 * @param {T[]} known
 * @param {string} value
 * @param {string} word
 * @param {Tell} tell
 * @returns {T}
 */
function pick(known, value, word, tell) {
  const found = known.find((one) => one === value);
  if (found === undefined) tell(word);
  return found ?? known[0];
}

/**
 * The filters of the tab, with their known values in the order of the page. Answers keeps those of Explore: it does not
 * show the rounds, but they gave the set of questions.
 * @param {Data} data
 * @param {Pick<Wanted, "tab" | "filters">} wanted
 * @param {Tell} tell
 */
function settleFilters(data, { tab, filters }, tell) {
  for (const key of Object.keys(filters)) findFilter(data, key); // an unknown one is an error
  /** @type {[string, string[]][]} */
  const kept = [];
  for (const { key, label, reads, tabs } of data.filters) {
    const values = filters[key] ?? [];
    if (values.length === 0) continue;
    if (tabs.length === 0 || (tab === "explore" && !tabs.includes(tab))) {
      tell("choice");
      continue;
    }
    let known = listValues(data, key).filter((value) => values.includes(value));
    if (values.some((value) => !known.includes(value))) tell("value", { filter: label });
    if (reads === "grade" && known.length > 1) {
      tell("one_value", { filter: label });
      known = known.slice(0, 1);
    }
    if (known.length > 0) kept.push([key, known]);
  }
  return Object.fromEntries(kept);
}

/**
 * The values that the chart had for each filter that its figure set. They are filters of Explore, and an empty list is
 * one that the chart did not have.
 * @param {Data} data
 * @param {Wanted} wanted
 * @param {Tell} tell
 */
function settleChartFilters(data, { chart_filters }, tell) {
  const known = settleFilters(data, { tab: "explore", filters: chart_filters }, tell);
  return Object.fromEntries(Object.keys(chart_filters).map((key) => [key, known[key] ?? []]));
}

/**
 * What the chart draws.
 * @param {Data} data
 * @param {Wanted} wanted
 * @param {Tell} tell
 */
function settleChart(data, wanted, tell) {
  const { filters, marks, point } = wanted;
  const measures = data.measures.map(({ key }) => key);
  const measure = pick(measures, wanted.measure, "measure", tell);
  const [usualAlong, usualSplit] = [data.along[0], data.split_by[0]];
  const alongs = data.along.map(({ filter }) => filter);
  const splits = data.split_by.map(({ filter }) => filter);
  let along = pick(alongs, wanted.along, "way", tell);
  let split_by = pick(splits, wanted.split_by, "way", tell);
  if (along === split_by) {
    tell("same_way", { line: usualSplit.label, along: usualAlong.label });
    [along, split_by] = [usualAlong.filter, usualSplit.filter];
  }

  const most = data.limits.most_lines;
  const known = listValues(data, MODEL);
  const ticked = [...new Set(wanted.models)].filter((model) => known.includes(model));
  if (wanted.models.some((model) => !known.includes(model))) tell("model");
  if (ticked.length > most) tell("most_models", { most });
  const models = ticked.slice(0, most);

  const lines = listShown(data, { models, filters }, split_by);
  const isDrawn = point && lines.includes(point.line) && listShown(data, { models, filters }, along).includes(point.at);
  if (point && !isDrawn) tell("point");
  return { measure, along, split_by, models, marks: giveMarks(marks, lines, most), point: isDrawn ? point : null };
}

/**
 * What Answers shows: one model in one round, what it is compared with, and the open answer.
 * @param {Data} data
 * @param {Wanted} wanted
 * @param {Tell} tell
 */
function settleReading(data, { model, round, series, against, answer }, tell) {
  const side = settleSide(data, { model, round }, tell);
  let other = null;
  if (against) {
    other = settleSide(data, against, () => {});
    if (other.model !== against.model || other.round !== against.round) {
      tell("against");
      other = null;
    }
  }
  const isThere = answer && hasAnswer(data, answer.is_against ? other : side, answer);
  if (answer && !isThere) tell("answer");
  const isCounted = series === null || series <= countSeries(data, side);
  // A series of a model or a round that is left out goes with it.
  if (!isCounted && side.model === model && side.round === round) tell("series");
  return {
    ...side,
    series: isCounted ? series : null,
    against: /** @type {State["against"]} */ (other),
    answer: isThere ? answer : null,
  };
}

/**
 * How many series the shop that has the most of them has: its runs of this model in this round.
 * @param {Data} data
 * @param {{ model: string | null, round: string | null }} side
 */
export function countSeries(data, { model, round }) {
  const shops = openRuns(data)
    .filter((run) => run.model_id === model && run.round === round)
    .map((run) => run.shop_id);
  return Math.max(0, ...shops.map((shop) => shops.filter((one) => one === shop).length));
}

/**
 * A model with a round that asked it. A model that one round only asked, but for the repeats, has this round, because no
 * choice is left.
 * @param {Data} data
 * @param {{ model: string | null, round: string | null }} side
 * @param {Tell} tell
 */
function settleSide(data, side, tell) {
  const model = listValues(data, MODEL).find((one) => one === side.model) ?? null;
  const known = listValues(data, ROUND).find((one) => one === side.round) ?? null;
  if (side.model !== null && model === null) tell("model");
  if (side.round !== null && known === null) tell("round");
  if (model === null) return { model, round: known };
  const asked = new Set(
    openRuns(data)
      .filter((run) => run.model_id === model)
      .map((run) => run.round),
  );
  if (known !== null && asked.has(known)) return { model, round: known };
  if (known !== null) tell("not_asked");
  const own = leaveRepeats(data, [...asked], (key) => key);
  return { model, round: own.length === 1 ? own[0] : null };
}

/**
 * Did this side get this question?
 * @param {Data} data
 * @param {{ model: string | null, round: string | null } | null} side
 * @param {NonNullable<State["answer"]>} answer
 */
function hasAnswer(data, side, { shop_id, question_id }) {
  const isAsked = openRuns(data).map(
    (run) => run.model_id === side?.model && run.round === side?.round && run.shop_id === shop_id,
  );
  return data.answers.question_id.some((one, index) => one === question_id && isAsked[data.answers.run[index]]);
}
