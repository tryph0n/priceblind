/* What changed for a model since the round before that asked it, or since the round that a repeat asks again, as the
 * filters keep them: the words under the rounds of a chart, and the sentence of a point.
 */

import { keepCells } from "./cells.js";
import { readEffort } from "./efforts.js";
import { pairQuestions } from "./pairs.js";
import { findRepeated } from "./repeats.js";
import { isKept, SHOP } from "./view.js";

/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./efforts.js").Effort} Effort */
/** @typedef {import("./view.js").View} View */

/**
 * One model in one round, against the round `since`: see `findSince`. The questions are lines of `questions`: those that
 * have other words or another expected answer now, the new ones, and those that are no longer asked.
 * @typedef {object} Change
 * @property {string} model
 * @property {string} at
 * @property {string} since
 * @property {string[]} words of `WORDS` in results_page/rounds.py, in the order of data.json
 * @property {{ before: Effort, now: Effort } | null} effort null: it is the same
 * @property {{ changed: number[], added: number[], removed: number[] }} questions
 */

/**
 * The changes of each model in each round that the filters keep, but its first one: it has no round before. A repeat has
 * its changes too, and nothing is compared with it.
 * @param {Opened} opened
 * @param {View["filters"]} filters
 * @returns {Change[]}
 */
export function listChanges(opened, filters) {
  /** @type {Map<string, Map<number, Map<number, Answer>>>} */
  const asked = new Map(); // the first answer to each question, by model and by round
  for (const cell of keepCells(opened, filters)) {
    const rounds = asked.get(cell.run.model_id) ?? new Map();
    asked.set(cell.run.model_id, rounds);
    const at = opened.rounds.get(cell.run.round)?.index ?? -1;
    const questions = rounds.get(at) ?? new Map();
    rounds.set(at, questions);
    for (const [question, [first]] of cell.asked) questions.set(question, first);
  }
  const { rounds: names } = opened.data;
  return [...asked].flatMap(([model, rounds]) =>
    [...rounds.keys()]
      .sort((one, other) => one - other)
      .flatMap((at, index, all) => {
        const since = findSince(opened.data, model, all.slice(0, index), at);
        if (since === undefined) return [];
        const words = listWords(opened, { model, since, at }, filters[SHOP]);
        const questions = compareQuestions(opened, rounds.get(since) ?? new Map(), rounds.get(at) ?? new Map());
        const change = { model, at: names[at].key, since: names[since].key };
        return [{ ...change, words, effort: compareEfforts(opened.data, change), questions }];
      }),
  );
}

/**
 * The round to compare a round with, as its line of `rounds`: the one that a repeat asks again, or else the last one
 * before it that is not a repeat. Another effort can be between a repeat and its round, and its changes are not those of
 * the repeat.
 * @param {Opened["data"]} data
 * @param {string} model
 * @param {number[]} earlier the rounds before it that asked the model and that the filters keep
 * @param {number} at
 */
function findSince(data, model, earlier, at) {
  const { rounds } = data;
  const again = findRepeated(data, rounds[at].key, model);
  return earlier.find((round) => rounds[round].key === again) ?? earlier.findLast((round) => !rounds[round].repeat);
}

/**
 * The words of what is not the same after one round and up to another. A filter can leave out rounds between the two, and
 * what changed there and came back to its first value in each shop is no change. Nor is a value that came after the first
 * of the two rounds, also when it changed since: the first round gives nothing to compare it with.
 * @param {Opened} opened
 * @param {{ model: string, since: number, at: number }} between
 * @param {string[] | undefined} shops
 */
function listWords({ data }, { model, since, at }, shops) {
  /** @type {Map<string, Map<string, { first: string, now: string }>>} */
  const values = new Map(); // by word, then by shop
  for (const { model_id, round, changed } of data.changes) {
    if (model_id !== model || round <= since || round > at) continue;
    if (round < at && data.rounds[round].repeat) continue;
    for (const { word, shop_id, before, after } of changed) {
      const ofWord = values.get(word) ?? new Map();
      values.set(word, ofWord);
      // Without a shop, the change is the one of each shop that the round asked again.
      for (const shop of shop_id === null ? listAskedAgain(data, model, round) : [shop_id])
        ofWord.set(shop, { first: ofWord.get(shop)?.first ?? before, now: after });
    }
  }
  return [...values]
    .filter(([word, shown]) =>
      [...shown].some(
        ([shop, { first, now }]) =>
          isKept(shops, shop) && first !== now && hasValue(data, word, { model, shop, upTo: since }),
      ),
    )
    .map(([word]) => word);
}

/**
 * Whether a round up to this one, but for the repeats, gave a value to a word, for one model in one shop. Each run has a
 * value for each word, but its answers can have no grade, and its provider can name no model: see `describe_state` in
 * results_page/rounds.py.
 * @param {Opened["data"]} data
 * @param {string} word
 * @param {{ model: string, shop: string, upTo: number }} of
 */
function hasValue({ rounds, runs, sources }, word, { model, shop, upTo }) {
  const asked = runs.filter(
    (run) => run.model_id === model && run.shop_id === shop && run.round <= upTo && !rounds[run.round].repeat,
  );
  if (word === "serves") return asked.some(({ served }) => served.length > 0);
  if (word === "graders") return asked.some((run) => run.sources.length > 0);
  if (word === "rule") return asked.some((run) => run.sources.some((source) => sources[source].rule_sha256 !== null));
  return asked.length > 0;
}

/**
 * @param {Opened["data"]} data
 * @param {Pick<Change, "model" | "at" | "since">} between
 * @returns {Change["effort"]}
 */
function compareEfforts(data, { model, at, since }) {
  const [before, now] = [since, at].map((round) => readEffort(data, model, round));
  return before.effort === now.effort ? null : { before, now };
}

/**
 * The shops of one model in one round that an earlier round asked too.
 * @param {Opened["data"]} data
 * @param {string} model
 * @param {number} at
 */
function listAskedAgain({ runs }, model, at) {
  const mine = runs.filter((run) => run.model_id === model);
  const before = new Set(mine.filter(({ round }) => round < at).map(({ shop_id }) => shop_id));
  return [...new Set(mine.filter(({ round }) => round === at).map(({ shop_id }) => shop_id))].filter((shop) =>
    before.has(shop),
  );
}

/**
 * @param {Opened} opened
 * @param {Map<number, Answer>} before
 * @param {Map<number, Answer>} after
 * @returns {Change["questions"]}
 */
function compareQuestions({ data }, before, after) {
  /** @type {Change["questions"]} */
  const found = { changed: [], added: [], removed: [] };
  if (before.size === after.size && [...before.keys()].every((question) => after.has(question))) return found;
  for (const pair of pairQuestions(data.questions, [...before.values()], [...after.values()])) {
    if (pair.before === null) found.added.push(pair.after?.question_index ?? -1);
    else if (pair.after === null) found.removed.push(pair.before.question_index);
    else if (pair.before.question_index !== pair.after.question_index) found.changed.push(pair.after.question_index);
  }
  return found;
}
