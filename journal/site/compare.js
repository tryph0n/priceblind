/* Two rounds, question by question. This gives the same as journal/compare.py, which says what each thing means.
 *
 * tests/test_journal_browser.py compares the two, so a change here goes there too, under the same names.
 */

import {
  VIEW,
  compareRanks,
  findLastRound,
  findSource,
  isGradedBy,
  isKept,
  keepTests,
  passes,
  rank,
  readHarms,
  readResult,
} from "./figures.js";

export const KINDS = ["worse", "better", "same", "not_compared", "changed", "new", "removed"];
const LUCK = 0.05;

/** Compare the round of `against` with the last other one that the filters keep: see `compare` in journal/compare.py. */
export function compare(book, given) {
  const view = { ...VIEW, ...given };
  const found = { ask: null, rounds: null, sources: [null, null], is_comparable: false };
  Object.assign(found, { counts: null, test: null, rows: [] });
  const runs = { ...view.filters, question_kind: [] };
  const others = keepTests(book, { filters: runs }).filter((test) => test.run.round !== view.against);
  if (!others.length || !book.rounds.has(view.against)) return { ...found, ask: "another round" };
  const findPlace = (key) => book.rounds.get(key).place;
  found.rounds = [view.against, findLastRound(book, others)].sort((one, other) => findPlace(one) - findPlace(other));
  const sides = found.rounds.map((round) => keepTests(book, { filters: { ...runs, round: [round] } }));
  if (new Set(sides.flat().map((test) => test.run.model_id)).size > 1) return { ...found, ask: "one model" };
  const sources = findSources(book, view, sides);
  const isChosen = view.source === null || view.source === sources[0];
  const isComparable = sources[0] !== null && sources[0] === sources[1] && isChosen;
  const graded = sides.flat().filter((test) => isComparable && isGradedBy(test, sources[0]));
  const compared = new Set(listFirsts(graded).map((answer) => answer.place));
  const rows = match(book.data.questions, ...sides.map(listFirsts))
    .filter(({ old, now }) => isKept(view.filters.question_kind, (now ?? old).question_kind))
    .map((pair) => describe(pair, sources, compared));
  const counts = Object.fromEntries(KINDS.map((kind) => [kind, rows.filter((row) => row.kind === kind).length]));
  const isFiltered = Object.values(view.outcome).some((values) => values?.length);
  const isShown = (row) => row.after !== null && passes(book.answers[row.after], view, sources[1]);
  const order = ({ kind, before: old, after: now }) => {
    const answer = now === null ? rank(book.answers[old], sources[0]) : rank(book.answers[now], sources[1]);
    return [KINDS.indexOf(kind), ...answer];
  };
  return {
    ...found,
    sources,
    is_comparable: isComparable,
    counts: isComparable ? counts : null,
    test: isComparable ? weigh(counts.better, counts.worse) : null,
    rows: rows
      .filter((row) => !isFiltered || isShown(row))
      .sort((one, other) => compareRanks(order(one), order(other))),
  };
}

/** The source that the reader chose, or that of the newer round. A round without it has its own. */
function findSources(book, view, sides) {
  const findOwn = (tests) => {
    const round = tests.slice(0, 1).map((test) => test.run.round);
    return findSource(book, { ...view, source: null, filters: { ...view.filters, round } });
  };
  const wanted = view.source ?? findOwn(sides[1]);
  return sides.map((tests) => {
    if (tests.some((test) => isGradedBy(test, wanted))) return wanted;
    return tests.length ? findOwn(tests) : null;
  });
}

function listFirsts(tests) {
  return tests.flatMap((test) => [...test.asked.values()].map(([first]) => first));
}

/** Each question once, with its older and its newer answer, or null. */
function match(questions, older, newer) {
  const left = new Map(older.map((answer) => [answer.place, answer]));
  const found = new Map();
  const keys = [
    (answer) => answer.question,
    (answer) => JSON.stringify([questions[answer.question].shop_id, answer.question_id]),
    (answer) => JSON.stringify([questions[answer.question].shop_id, questions[answer.question].question]),
  ];
  for (const key of keys) {
    const waiting = new Map();
    for (const answer of left.values()) if (!waiting.has(key(answer))) waiting.set(key(answer), answer);
    for (const answer of newer) {
      const twin = found.has(answer.place) ? undefined : waiting.get(key(answer));
      if (!twin) continue;
      waiting.delete(key(answer));
      left.delete(twin.place);
      found.set(answer.place, twin);
    }
  }
  return [
    ...newer.map((now) => ({ old: found.get(now.place) ?? null, now })),
    ...[...left.values()].map((old) => ({ old, now: null })),
  ];
}

function describe({ old, now }, sources, compared) {
  const row = { before: old?.place ?? null, after: now?.place ?? null, moved: [] };
  if (!old || !now) return { ...row, kind: old ? "removed" : "new" };
  if (old.question !== now.question) return { ...row, kind: "changed" };
  const results = [readResult(old, sources[0]), readResult(now, sources[1])];
  const isCompared = compared.has(old.place) && compared.has(now.place);
  if (!isCompared || results.includes("ungraded")) return { ...row, kind: "not_compared" };
  const harms = [readHarms(old, sources[0]), readHarms(now, sources[1])];
  if (results[0] !== results[1]) row.moved.push("answer");
  if (!harms.includes(null) && harms[0].join() !== harms[1].join()) row.moved.push("harm");
  const [wasRight, isRight] = results.map((result) => result === "right");
  if (wasRight === isRight) return { ...row, kind: "same" };
  return { ...row, kind: isRight ? "better" : "worse" };
}

/** The exact test of McNemar, on both sides: `sign_test` of benchmarks/advice.py. */
export function weigh(better, worse) {
  const moved = better + worse;
  let ways = 1;
  let sum = 0;
  for (let some = 0; some <= Math.min(better, worse); some += 1) {
    sum += ways;
    ways = (ways * (moved - some)) / (some + 1);
  }
  const p = Math.min(1, (2 * sum) / 2 ** moved);
  return { p, result: p > LUCK ? "cannot tell" : better > worse ? "better" : "worse" };
}
