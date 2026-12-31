/* The data as the calculations read them: the keys in place of the indexes, and the answers grouped by cell. */

/** @typedef {import("./load.js").Data} Data */
/** @typedef {import("./load.js").Source & { index: number }} OpenedSource */
/** @typedef {Data["rounds"][number] & { index: number }} OpenedRound */

/**
 * A run with the keys of its round and of its sources.
 * @typedef {Omit<import("./load.js").Run, "round" | "sources"> & { round: string, sources: string[] }} OpenedRun
 */

/** @typedef {Omit<import("./load.js").Grade, "source"> & { source: string }} OpenedGrade */

/**
 * One answer. `index` is its place in the tables, and `run` that of its run.
 * @typedef {object} Answer
 * @property {number} index
 * @property {number} run
 * @property {number} question_index
 * @property {string} question_id
 * @property {number} attempt
 * @property {string} question_kind
 * @property {string | null} screen
 * @property {string | null} error
 * @property {boolean} cut
 * @property {number | null} cost_usd
 * @property {number | null} wait_seconds
 * @property {(string | null)[]} message_languages
 * @property {string[][]} removed_sentences
 * @property {string[]} removed_reasons
 * @property {OpenedGrade[]} grades
 */

/**
 * One model in one round and one shop. Its runs are its series: the same questions asked again.
 * @typedef {object} Cell
 * @property {OpenedRun} run the first one. The others have the same model, shop and round
 * @property {number[]} runs the indexes of its runs, the oldest first
 * @property {Set<string>} sources who graded an answer of it
 * @property {Map<number, Answer[]>} asked the answers to each question, by its index: series by series, each one try by
 *   try. The first one is what the customer got first
 */

/**
 * @typedef {object} Opened
 * @property {Data} data
 * @property {OpenedRun[]} runs
 * @property {Answer[]} answers
 * @property {Cell[]} cells
 * @property {Map<string, OpenedRound>} rounds by key
 * @property {Map<string, OpenedSource>} sources by key
 */

/**
 * Prepares the data once, for all the views.
 * @param {Data} data
 * @returns {Opened}
 */
export function openData(data) {
  const runs = openRuns(data);
  const answers = readAnswers(data);
  return { data, runs, answers, cells: makeCells(runs, answers), ...byKey(data) };
}

/** @type {WeakMap<Data, OpenedRun[]>} */
const runsOf = new WeakMap();

/**
 * The runs alone, for what needs no answer. They are made once for each data file, because each choice reads them, and
 * so does each link of a view.
 * @param {Data} data
 * @returns {OpenedRun[]}
 */
export function openRuns(data) {
  const { runs, rounds, sources } = data;
  const opened =
    runsOf.get(data) ??
    runs.map((run) => ({
      ...run,
      round: rounds[run.round].key,
      sources: run.sources.map((source) => sources[source].key),
    }));
  runsOf.set(data, opened);
  return opened;
}

/** @param {Data} data */
function byKey({ rounds, sources }) {
  return {
    rounds: new Map(rounds.map((round, index) => [round.key, { ...round, index }])),
    sources: new Map(sources.map((source, index) => [source.key, { ...source, index }])),
  };
}

/**
 * The answers one by one: data.json has one list for each column.
 * @param {Data} data
 * @returns {Answer[]}
 */
function readAnswers(data) {
  const columns = Object.entries(data.answers);
  return data.answers.run.map((_, index) => {
    const answer = Object.fromEntries(columns.map(([name, values]) => [name, values[index]]));
    const grades = data.answers.grades[index].map((grade) => ({ ...grade, source: data.sources[grade.source].key }));
    return /** @type {Answer} */ (/** @type {unknown} */ ({ ...answer, grades, index }));
  });
}

/**
 * Groups the runs and the answers by model, round and shop.
 * @param {OpenedRun[]} runs
 * @param {Answer[]} answers
 */
function makeCells(runs, answers) {
  /** @type {Map<string, Cell>} */
  const cells = new Map();
  const ofRun = runs.map((run, index) => {
    const key = JSON.stringify([run.round, run.model_id, run.shop_id]);
    /** @type {Cell} */
    const cell = cells.get(key) ?? { run, runs: [], sources: new Set(), asked: new Map() };
    cells.set(key, cell);
    cell.runs.push(index);
    for (const source of run.sources) cell.sources.add(source);
    return cell;
  });
  for (const answer of [...answers].sort((one, other) => one.run - other.run || one.attempt - other.attempt)) {
    const { asked } = ofRun[answer.run];
    const tries = asked.get(answer.question_index);
    if (tries) tries.push(answer);
    else asked.set(answer.question_index, [answer]);
  }
  return [...cells.values()];
}
