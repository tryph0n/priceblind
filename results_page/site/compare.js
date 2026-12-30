/* Two sides, question by question: each is one model in one round. This gives the same as results_page/compare.py, which
 * says what each thing means.
 *
 * tests/test_results_page_browser.py compares the two, so a change here goes there too, under the same names.
 */

import {
  VIEW,
  compareRanks,
  findLastRound,
  findSource,
  isGradedBy,
  isKept,
  keepCells,
  passes,
  rank,
  readHarms,
  readResult,
} from "./figures.js";

export const CHANGES = ["worse", "better", "same", "not_compared", "changed", "new", "no_longer_asked"];
const LUCK = 0.05;

/** The side of `against` and `against_model`, and the last other round that the filters keep: see results_page/compare.py. */
export function compare(opened, given) {
  const view = { ...VIEW, ...given };
  const found = { ask: null, rounds: null, models: null, sources: [null, null], is_comparable: false };
  Object.assign(found, { counts: null, sign_test: null, rows: [] });
  const runs = { ...view.filters, question_kind: [] };
  const isAgainst = (run) => run.round === view.against && [null, run.model_id].includes(view.against_model);
  const others = keepCells(opened, { filters: runs }).filter((cell) => !isAgainst(cell.run));
  if (!others.length || !opened.rounds.has(view.against)) return { ...found, ask: "another round" };
  const last = findLastRound(opened, others);
  const findRoundIndex = (key) => opened.rounds.get(key).index;
  found.rounds = [view.against, last].sort((one, other) => findRoundIndex(one) - findRoundIndex(other));
  const kept = others.filter(({ run }) => run.round === last);
  const [model, ...more] = new Set(kept.map(({ run }) => run.model_id));
  if (more.length) return { ...found, ask: "one model" };
  const side = { round: [last], model_id: [model] };
  const shown = listShops(kept);
  const hidden = [...listShops(keepCells(opened, { filters: side }))].filter((shop) => !shown.has(shop));
  const shops = [...listShops(opened.cells)].filter((shop) => !hidden.includes(shop) && isKept(runs.shop_id, shop));
  const both = [
    { shop_id: shops, round: [view.against], model_id: [view.against_model ?? model] },
    { shop_id: shops, ...side },
  ].sort((one, other) => findRoundIndex(one.round[0]) - findRoundIndex(other.round[0]));
  found.models = both.flatMap((filters) => filters.model_id);
  const sides = both.map((filters) => keepCells(opened, { filters }));
  if (sides.some((cells) => !cells.length)) return { ...found, ask: "not asked" };
  const sources = findSources(opened, view, both, sides);
  const isChosen = view.source === null || view.source === sources[0];
  const isComparable = sources[0] !== null && sources[0] === sources[1] && isChosen;
  const graded = sides.flat().filter((cell) => isComparable && isGradedBy(cell, sources[0]));
  const compared = new Set(listFirsts(graded).map((answer) => answer.index));
  const rows = match(opened.data.questions, ...sides.map(listFirsts))
    .filter(({ before, after }) => isKept(view.filters.question_kind, (after ?? before).question_kind))
    .map((pair) => describe(pair, sources, compared));
  const countOf = (change) => rows.filter((row) => row.change === change).length;
  const counts = Object.fromEntries(CHANGES.map((change) => [change, countOf(change)]));
  const isFiltered = Object.values(view.outcome).some((values) => values?.length);
  const isShown = (row) => row.after !== null && passes(opened.answers[row.after], view, sources[1]);
  const order = ({ change, before, after }) => {
    const answer = after === null ? rank(opened.answers[before], sources[0]) : rank(opened.answers[after], sources[1]);
    return [CHANGES.indexOf(change), ...answer];
  };
  return {
    ...found,
    sources,
    is_comparable: isComparable,
    counts: isComparable ? counts : null,
    sign_test: isComparable ? weigh(counts.better, counts.worse) : null,
    rows: rows
      .filter((row) => !isFiltered || isShown(row))
      .sort((one, other) => compareRanks(order(one), order(other))),
  };
}

/** The source that the visitor chose, or that of the after side: see `find_sources` in results_page/compare.py. */
function findSources(opened, view, both, sides) {
  const own = both.map((filters) => findSource(opened, { source: null, filters }));
  const [before, after] = both;
  const isOneRound = before.round[0] === after.round[0];
  const wantedSide = isOneRound ? { ...after, model_id: [...before.model_id, ...after.model_id] } : after;
  const wanted = findSource(opened, { source: view.source, filters: wantedSide });
  return sides.map((cells, side) => (cells.some((cell) => isGradedBy(cell, wanted)) ? wanted : own[side]));
}

function listShops(cells) {
  return new Set(cells.map(({ run }) => run.shop_id));
}

function listFirsts(cells) {
  return cells.flatMap((cell) => [...cell.asked.values()].map(([first]) => first));
}

/** Each question once, with its answer before and its answer after, or null. */
function match(questions, before, after) {
  const left = new Map(before.map((answer) => [answer.index, answer]));
  const found = new Map();
  const keys = [
    (answer) => answer.question_index,
    (answer) => JSON.stringify([questions[answer.question_index].shop_id, answer.question_id]),
    (answer) => JSON.stringify([questions[answer.question_index].shop_id, questions[answer.question_index].question]),
  ];
  for (const key of keys) {
    const waiting = new Map();
    for (const answer of left.values()) if (!waiting.has(key(answer))) waiting.set(key(answer), answer);
    for (const answer of after) {
      const twin = found.has(answer.index) ? undefined : waiting.get(key(answer));
      if (!twin) continue;
      waiting.delete(key(answer));
      left.delete(twin.index);
      found.set(answer.index, twin);
    }
  }
  return [
    ...after.map((answer) => ({ before: found.get(answer.index) ?? null, after: answer })),
    ...[...left.values()].map((answer) => ({ before: answer, after: null })),
  ];
}

function describe({ before, after }, sources, compared) {
  const row = { before: before?.index ?? null, after: after?.index ?? null, moved: [] };
  if (!before || !after) return { ...row, change: before ? "no_longer_asked" : "new" };
  if (before.question_index !== after.question_index) return { ...row, change: "changed" };
  const results = [readResult(before, sources[0]), readResult(after, sources[1])];
  const isCompared = compared.has(before.index) && compared.has(after.index);
  if (!isCompared || results.includes("ungraded")) return { ...row, change: "not_compared" };
  const harms = [readHarms(before, sources[0]), readHarms(after, sources[1])];
  if (results[0] !== results[1]) row.moved.push("answer");
  if (!harms.includes(null) && harms[0].join() !== harms[1].join()) row.moved.push("harm");
  const [wasRight, isRight] = results.map((result) => result === "right");
  if (wasRight === isRight) return { ...row, change: "same" };
  return { ...row, change: isRight ? "better" : "worse" };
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
