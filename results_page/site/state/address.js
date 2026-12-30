/* The state as an address, and back: "#explore?measure=cost&models=INVENTED%2Fsmall&mark.0=INVENTED%2Fsmall".
 *
 * The tab, then a query as in any address (`URLSearchParams` writes and reads it). It is after the "#", so a link to a
 * view is a plain link and the page does not load again. A filter is "filter." and its key, so a filter that is added in
 * Python never takes the name of another choice. "chart." and its key is what the chart had in place of a filter that its
 * figure set, with no value when it had none.
 */

import { settle } from "./settle.js";
import { openPage, TABS } from "./state.js";

/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("./state.js").State} State */

const YES = "yes";
const OTHER_SIDE = "against";

/**
 * The address of a state, from its "#". What is as on a page that just opened is not in it, but for what a chart draws:
 * a link must show the same chart when the first measure or the first way to draw becomes another one in Python.
 * @param {Data} data
 * @param {State} state
 */
export function write(data, state) {
  const usual = openPage(data);
  const query = new URLSearchParams();
  const add = (/** @type {string} */ name, /** @type {string | number | null | undefined} */ value) => {
    if (value !== null && value !== undefined) query.append(name, String(value));
  };
  for (const name of /** @type {const} */ (["measure", "along", "split_by"])) {
    if (state.models.length > 0 || state[name] !== usual[name]) add(name, state[name]);
  }
  if (state.numbers) add("numbers", YES);
  for (const model of state.models) add("models", model);
  for (const [line, mark] of Object.entries(state.marks)) add(`mark.${mark}`, line);
  add("point_line", state.point?.line);
  add("point_at", state.point?.at);
  for (const [key, values] of Object.entries(state.filters)) {
    for (const value of values) add(`filter.${key}`, value);
  }
  for (const [key, values] of Object.entries(state.chart_filters)) {
    for (const value of values.length > 0 ? values : [""]) add(`chart.${key}`, value);
  }
  if (state.all_questions) add("all_questions", YES);
  add("model", state.model);
  add("round", state.round);
  add("series", state.series);
  add("against_model", state.against?.model);
  add("against_round", state.against?.round);
  add("answer_shop", state.answer?.shop_id);
  add("answer", state.answer?.question_id);
  if (state.answer?.is_against) add("answer_side", OTHER_SIDE);
  const text = query.toString();
  return `#${state.tab}${text && `?${text}`}`;
}

/**
 * The tab of an address that already has something to show in it: a view, or the tab Data, which has no choice. It needs
 * no data, and `read` still says if the choices are good.
 * @param {string} hash
 * @returns {import("./state.js").Tab | null}
 */
export function findShownTab(hash) {
  const [name, query] = hash.replace(/^#/, "").split("?");
  const tab = TABS.find((one) => one === name);
  return tab && (query || tab === "data") ? tab : null;
}

/**
 * The state that an address gives, and the choices that it names and that the page cannot follow. Those are left out,
 * and the rest of the view stays.
 * @param {Data} data
 * @param {string} hash the address from its "#", or an empty text
 */
export function read(data, hash) {
  const usual = openPage(data);
  const [tab, ...rest] = hash.replace(/^#/, "").split("?");
  const query = openQuery(rest.join("?"));

  const series = query.take("series");
  const isSeries = /^[1-9]\d{0,2}$/.test(series ?? "1");
  if (!isSeries) query.refuse();
  const point = query.takePair("point_line", "point_at");
  const against = query.takePair("against_model", "against_round");
  const answer = query.takePair("answer_shop", "answer");
  const isAgainst = query.takeOnly("answer_side", OTHER_SIDE);
  if (isAgainst && !answer) query.refuse();
  const { state, problems } = settle(data, {
    tab: tab || usual.tab,
    measure: query.take("measure") ?? usual.measure,
    along: query.take("along") ?? usual.along,
    split_by: query.take("split_by") ?? usual.split_by,
    numbers: query.takeOnly("numbers", YES),
    models: query.takeAll("models"),
    marks: query.takeMarks(data.limits.most_lines),
    point: point && { line: point[0], at: point[1] },
    filters: Object.fromEntries(data.filters.map(({ key }) => [key, query.takeAll(`filter.${key}`)])),
    all_questions: query.takeOnly("all_questions", YES),
    chart_filters: Object.fromEntries(
      data.filters.flatMap(({ key }) => {
        const values = query.takeAll(`chart.${key}`);
        return values.length > 0 ? [[key, values.filter((value) => value !== "")]] : [];
      }),
    ),
    model: query.take("model"),
    round: query.take("round"),
    series: series !== null && isSeries ? Number(series) : null,
    against: against && { model: against[0], round: against[1] },
    answer: answer && { shop_id: answer[0], question_id: answer[1], is_against: isAgainst },
  });
  if (!query.isAllRead()) problems.push({ word: "choice", values: {} });
  return { state, problems: dropRepeats(problems) };
}

/**
 * The names and the values of an address. Each name that is read leaves the query, so what stays at the end is not a
 * choice of this page.
 * @param {string} text
 */
function openQuery(text) {
  const query = new URLSearchParams(text);
  let isRefused = false;
  const refuse = () => {
    isRefused = true;
  };
  const isAllRead = () => !isRefused && [...query.keys()].length === 0;
  const takeAll = (/** @type {string} */ name) => {
    const values = query.getAll(name);
    query.delete(name);
    return values;
  };
  // A choice of one value. The first one counts.
  const take = (/** @type {string} */ name) => {
    const [value = null, ...others] = takeAll(name);
    if (others.length > 0) refuse();
    return value;
  };
  const takeOnly = (/** @type {string} */ name, /** @type {string} */ only) => {
    const value = take(name);
    if (value !== null && value !== only) refuse();
    return value === only;
  };
  // A choice of two names, such as a point. With one of the two, the other is a text that no data have.
  const takePair = (/** @type {string} */ one, /** @type {string} */ other) => {
    const [first, second] = [take(one), take(other)];
    return first === null && second === null ? null : [first ?? "", second ?? ""];
  };
  // A mark has one line, and a line one mark.
  const takeMarks = (/** @type {number} */ most) => {
    const marks = Array.from({ length: most }, (_, mark) => ({ line: take(`mark.${mark}`), mark }));
    const given = marks.flatMap(({ line, mark }) => (line === null ? [] : [{ line, mark }]));
    if (new Set(given.map(({ line }) => line)).size < given.length) refuse();
    return Object.fromEntries(given.map(({ line, mark }) => [line, mark]));
  };
  return { refuse, isAllRead, takeAll, take, takeOnly, takePair, takeMarks };
}

/**
 * Each sentence once.
 * @param {import("./settle.js").Problem[]} problems
 */
function dropRepeats(problems) {
  const texts = problems.map((one) => JSON.stringify(one));
  return problems.filter((_, index) => texts.indexOf(texts[index]) === index);
}
