/* Which cells a view counts, by which source of grades, and which questions its lines have in common. */

import { findChosenSource, findFilter, isKept, leaveRepeats, listChosen } from "./view.js";

/** @typedef {import("../data/load.js").Filter} Filter */
/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("../data/opened.js").Cell} Cell */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../data/opened.js").OpenedRun} OpenedRun */
/** @typedef {import("./view.js").View} View */

export const PROVISIONAL = "provisional";

/**
 * The cells that the filters keep, with the questions that they keep. The filters on the answers and the one on the
 * source change no cell.
 * @param {Opened} opened
 * @param {View["filters"]} filters
 */
export function keepCells(opened, filters) {
  const ofQuestions = listChosen(opened.data, filters, "question");
  const cells = keepRuns(opened, filters);
  if (ofQuestions.length === 0) return cells;
  return cells
    .map((cell) => {
      const isAsked = (/** @type {Answer[]} */ [first]) =>
        ofQuestions.every((filter) => isKept(filters[filter.key], readColumn(filter, cell, first)));
      return { ...cell, asked: new Map([...cell.asked].filter(([, tries]) => isAsked(tries))) };
    })
    .filter((cell) => cell.asked.size > 0);
}

/**
 * @param {Opened} opened
 * @param {View["filters"]} filters
 */
function keepRuns({ data, cells }, filters) {
  const isRunKept = chooseRuns(data, filters);
  return cells.filter(({ run }) => isRunKept(run));
}

/**
 * Which runs the filters keep.
 * @param {Opened["data"]} data
 * @param {View["filters"]} filters
 * @returns {(run: OpenedRun) => boolean}
 */
export function chooseRuns(data, filters) {
  const ofRuns = listChosen(data, filters, "run");
  return (run) => ofRuns.every(({ key, column }) => isKept(filters[key], readRun(run, column)));
}

/**
 * What a run has in the column of a filter on the runs.
 * @param {OpenedRun} run
 * @param {string} column
 * @returns {string}
 */
export function readRun(run, column) {
  return /** @type {Record<string, any>} */ (run)[column];
}

/**
 * What a question of a cell has in the column of a filter on the runs or on the questions.
 * @param {Filter} filter
 * @param {Cell} cell
 * @param {Answer} answer
 * @returns {string}
 */
export function readColumn({ reads, column }, cell, answer) {
  return reads === "run" ? readRun(cell.run, column) : /** @type {Record<string, any>} */ (answer)[column];
}

/**
 * The cells that the page chooses from by itself: see `leaveRepeats`.
 * @param {Opened} opened
 * @param {Cell[]} cells
 */
export function leaveRepeated({ data }, cells) {
  return leaveRepeats(data, cells, ({ run }) => run.round);
}

/**
 * The key of the last round of these cells, or null.
 * @param {Opened} opened
 * @param {Cell[]} cells
 */
export function findLastRound(opened, cells) {
  const last = Math.max(...cells.map(({ run }) => opened.rounds.get(run.round)?.index ?? -1));
  return opened.data.rounds[last]?.key ?? null;
}

/**
 * The source that the visitor chose. Else that of the last round with grades, but for the repeats: final grades go before
 * provisional ones, then the source with the most grades. null: no grade.
 *
 * The filter on the questions has no say: a kind that nobody graded in the last round would else bring the grader of an
 * older one.
 * @param {Opened} opened
 * @param {View["filters"]} filters
 * @param {string | null} [round] the only round that is shown
 */
export function findSource(opened, filters, round = null) {
  const chosen = findChosenSource(filters);
  if (chosen !== null) return chosen;
  const shown = keepRuns(opened, filters).filter(({ run }) => round === null || run.round === round);
  const graded = leaveRepeated(opened, shown).filter(({ sources }) => sources.size > 0);
  const last = findLastRound(opened, graded);
  /** @type {Map<string, number>} */
  const counts = new Map();
  for (const { run, asked } of graded) {
    if (run.round !== last) continue;
    for (const { source } of [...asked.values()].flat().flatMap(({ grades }) => grades)) {
      counts.set(source, (counts.get(source) ?? 0) + 1);
    }
  }
  const isProvisional = (/** @type {string} */ key) => opened.sources.get(key)?.graded_by === PROVISIONAL;
  // The sources are in their order, and a sort keeps the order of two equal ones.
  const [best] = [...opened.sources.keys()]
    .filter((key) => counts.has(key))
    .sort(
      (one, other) =>
        Number(isProvisional(one)) - Number(isProvisional(other)) || (counts.get(other) ?? 0) - (counts.get(one) ?? 0),
    );
  return best ?? null;
}

/**
 * The common questions of each line: those that each of its rounds asked, with the same words and the same expected
 * answer. A round without this line takes no question away.
 * The tab Data says this rule: "same" in results_page/words/dataset.py.
 * @param {Opened} opened
 * @param {Cell[]} cells
 * @param {string} splitBy
 * @returns {(cell: Cell, question: number, answer: Answer) => boolean} is this question a common one of its line?
 */
export function findCommonQuestions(opened, cells, splitBy) {
  const filter = findFilter(opened.data, splitBy);
  /** @type {Map<string, Map<string, Set<number>>>} */
  const lines = new Map(); // for each line, the questions of each of its rounds
  for (const cell of cells) {
    for (const [question, [first]] of cell.asked) {
      const line = readColumn(filter, cell, first);
      const rounds = lines.get(line) ?? new Map();
      lines.set(line, rounds);
      const questions = rounds.get(cell.run.round) ?? new Set();
      rounds.set(cell.run.round, questions.add(question));
    }
  }
  const common = new Map([...lines].map(([line, rounds]) => [line, shareAll([...rounds.values()])]));
  return (cell, question, answer) => common.get(readColumn(filter, cell, answer))?.has(question) ?? true;
}

/**
 * What all the sets have.
 * @param {Set<number>[]} sets at least one
 */
export function shareAll([first, ...others]) {
  return new Set([...first].filter((one) => others.every((other) => other.has(one))));
}
