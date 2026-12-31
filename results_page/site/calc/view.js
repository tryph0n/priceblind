/* What a visitor chose, in plain values, and the entries of data.json that it names. A name that is not there is an
 * error: the page would else show a false zero, or more than was asked.
 */

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Filter} Filter */
/** @typedef {import("../data/load.js").Measure} Measure */

/**
 * Each name is a `key` of data.json. A filter with no value keeps all.
 * @typedef {object} View
 * @property {string} measure
 * @property {string} along what the chart has along its bottom: the key of a filter
 * @property {string} split_by what the chart has one line for each of: the key of a filter
 * @property {Record<string, string[]>} filters the chosen values of each filter. The models are the filter `model`
 * @property {boolean} [all_questions] all of them, and not only the common questions of the rounds
 * @property {string | null} [round] the one round to show. The filter `round` still says which rounds give the common
 *   questions
 * @property {number | null} [series] how many series count for the faults, when a figure of another view gave it
 */

/** The filters that the page asks for by their name. */
export const ROUND = "round";
export const MODEL = "model";
export const SHOP = "shop";
export const KIND = "kind";
export const EFFORT = "effort";
export const SOURCE = "source";

/** The value of a filter for an empty list. */
export const NOTHING = "none";

/**
 * @template {{ key: string }} T
 * @param {T[]} entries
 * @param {string} key
 * @param {string} what
 * @returns {T}
 */
function findEntry(entries, key, what) {
  const entry = entries.find((one) => one.key === key);
  if (!entry) throw new Error(`There is no ${what} "${key}". There are: ${entries.map((one) => one.key).join(", ")}`);
  return entry;
}

/**
 * The entry of a measure in data.json.
 * @param {Data} data
 * @param {string} key
 */
export function findMeasure(data, key) {
  return findEntry(data.measures, key, "measure");
}

/**
 * The entry of a filter in data.json.
 * @param {Data} data
 * @param {string} key
 */
export function findFilter(data, key) {
  return findEntry(data.filters, key, "filter");
}

/**
 * The words of a value of a filter: the number of a round, the name of a shop.
 * @param {Data} data
 * @param {string} key of the filter
 * @param {string} value
 */
export function findLabel(data, key, value) {
  return findEntry(findFilter(data, key).values, value, `value of the filter ${key}`).label;
}

/**
 * The words of what a chart is along or split by: "over the rounds", "model".
 * @param {{ filter: string, label: string }[]} ways one of the two lists of the data
 * @param {string} filter
 */
export function findWay(ways, filter) {
  return ways.find((way) => way.filter === filter)?.label ?? filter;
}

/**
 * Stops at a name that the data do not have.
 * @param {Data} data
 * @param {View} view
 */
export function checkView(data, { measure, along, split_by, filters, round = null }) {
  findMeasure(data, measure);
  const ways = { along: data.along, split_by: data.split_by };
  for (const [list, key] of Object.entries({ along, split_by })) {
    const known = ways[/** @type {"along" | "split_by"} */ (list)].map(({ filter }) => ({ key: filter }));
    findEntry(known, key, `value of ${list}`);
  }
  if (along === split_by) throw new Error(`A chart cannot have "${along}" along its bottom and one line for each too`);
  checkFilters(data, filters);
  if (round !== null) findEntry(data.rounds, round, "round");
}

/**
 * Stops at a filter or a value that the data do not have, and at two sources of grades.
 * @param {Data} data
 * @param {View["filters"]} filters
 */
export function checkFilters(data, filters) {
  for (const [key, values] of Object.entries(filters)) {
    const filter = findFilter(data, key);
    for (const value of values) findEntry(filter.values, value, `value of the filter ${key}`);
    if (filter.reads === "grade" && values.length > 1) {
      throw new Error(`Only one ${key} at a time: two of them never share a figure`);
    }
  }
}

/**
 * The filters that have a chosen value, among those that read the same thing.
 * @param {Data} data
 * @param {View["filters"]} filters
 * @param {Filter["reads"]} reads
 */
export function listChosen(data, filters, reads) {
  return data.filters.filter((filter) => filter.reads === reads && filters[filter.key]?.length);
}

/**
 * Whether a round asks another one again.
 * @param {Pick<Data, "rounds">} data
 * @param {string} round
 */
export function isRepeat({ rounds }, round) {
  return rounds.some(({ key, repeat }) => key === round && repeat > 0);
}

/**
 * What the page chooses from by itself: all but those of the repeats, which ask a round again, often fewer times or for
 * fewer models. With only repeats, the visitor chose them, and all stay. When only repeats have a figure, those stay.
 * @template T
 * @param {Pick<Data, "rounds">} data
 * @param {T[]} some
 * @param {(one: T) => string} findRound the key of its round
 * @param {(one: T) => boolean} [hasFigure] all have one when it is not given
 */
export function leaveRepeats(data, some, findRound, hasFigure = () => true) {
  const own = some.filter((one) => !isRepeat(data, findRound(one)));
  if (own.some(hasFigure)) return own;
  const repeats = some.filter(hasFigure);
  if (repeats.length > 0) return repeats;
  return own.length > 0 ? own : some;
}

/**
 * The source of the grades that the visitor chose, or null.
 * @param {View["filters"]} filters
 */
export function findChosenSource(filters) {
  return filters[SOURCE]?.[0] ?? null;
}

/**
 * Do the chosen values keep this one? For a column that holds a list, one of its values is enough.
 * @param {string[] | undefined} chosen
 * @param {string | string[] | null} value
 */
export function isKept(chosen, value) {
  if (!chosen?.length) return true;
  return listValues(value).some((one) => chosen.includes(one));
}

/**
 * The values of a column, as the filter on it names them.
 * @param {string | string[] | null} value null: nobody can say it, so no filter keeps it
 */
function listValues(value) {
  if (value === null) return [];
  if (Array.isArray(value)) return value.length > 0 ? value : [NOTHING];
  return [value];
}
