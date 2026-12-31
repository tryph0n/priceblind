/* The state of the page: one plain object that holds each choice of the visitor, and what it is when the page opens.
 *
 * change.js gives a new state for a choice, settle.js makes sure that its choices are in the data, address.js writes it as
 * an address and reads it again, and store.js shows it. The measures, the filters, the ways to draw and their values are
 * those of data.json, so a new one in results_page/measures.py needs no change in this folder.
 *
 * A new choice goes in `State` and `openPage` here, in `settle`, and in `write` and `read`.
 */

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {"explore" | "answers" | "data"} Tab */

/**
 * A model, a round, a shop and a value of a filter are the `key` that data.json gives, never a number in a list.
 *
 * The visitor ticks `models` in Explore, and reads the answers of one `model` in one `round` in Answers. The ticks are
 * still there when the visitor goes back to the chart, unless the model that was read is not one of them: the chart then
 * shows this one alone. In Explore, what belongs to Answers alone (the last six) is as in `NOT_READING`.
 * @typedef {object} State
 * @property {Tab} tab
 * @property {string} measure
 * @property {string} along what the chart has along its bottom: the key of a filter
 * @property {string} split_by what the chart has one line for each of: the key of a filter
 * @property {boolean} numbers the view "Numbers" in place of the chart
 * @property {string[]} models the ticked ones, in the order of the ticks
 * @property {Record<string, number>} marks for each line (a model, a shop or a kind), its place in LOOKS of parts/marks.js
 * @property {{ line: string, at: string } | null} point the chosen point: its line, and its place along the axis
 * @property {Record<string, string[]>} filters the chosen values of each filter that has some
 * @property {boolean} all_questions all the questions, and not only those that each round asked
 * @property {Record<string, string[]>} chart_filters for each filter that the opened figure of the chart set, its values
 *   on the chart (none: an empty list). The return to the chart puts them back
 * @property {string | null} model
 * @property {string | null} round
 * @property {number | null} series how many series count, when a figure of Explore gave it
 * @property {{ model: string, round: string } | null} against the other side of a comparison
 * @property {{ shop_id: string, question_id: string, is_against: boolean } | null} answer the open one. `is_against`: it
 *   is an answer of the other side
 */

/** @type {Tab[]} */
export const TABS = ["explore", "answers", "data"];

/** The choices of Answers alone, before any choice. */
export const NOT_READING = Object.freeze({
  chart_filters: Object.freeze({}),
  model: null,
  round: null,
  series: null,
  against: null,
  answer: null,
});

/**
 * The filters of the chart. In Answers, they are not those of the list when a figure of the chart opened it.
 * @param {Pick<State, "filters" | "chart_filters">} state
 * @returns {State["filters"]}
 */
export function listChartFilters({ filters, chart_filters }) {
  return { ...filters, ...chart_filters };
}

/**
 * The state of a page that opens with nothing chosen. The first measure and the first ways to draw are the usual ones.
 * @param {Data} data
 * @returns {State}
 */
export function openPage(data) {
  return {
    tab: TABS[0],
    measure: data.measures[0].key,
    along: data.along[0].filter,
    split_by: data.split_by[0].filter,
    numbers: false,
    models: [],
    marks: {},
    point: null,
    filters: {},
    all_questions: false,
    ...NOT_READING,
  };
}

/**
 * The tab of an address that already has something to show in it: a view, or the tab Data, which has no choice. It needs
 * no data, and `read` still says if the choices are good.
 * @param {string} hash
 * @returns {Tab | null}
 */
export function findShownTab(hash) {
  const [name, query] = hash.replace(/^#/, "").split("?");
  const tab = TABS.find((one) => one === name);
  return tab && (query || tab === "data") ? tab : null;
}
