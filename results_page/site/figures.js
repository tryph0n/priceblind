/* The figures of the page, for any filter. This gives the same as results_page/figures.py, which says what each one means.
 *
 * tests/test_results_page_browser.py compares the two, so a change here goes there too, under the same names. Nothing here
 * touches the page: each function takes the data file and a view, and returns plain values.
 */

/** What a reader chose, whole: see VIEW in results_page/figures.py. */
export const VIEW = Object.freeze({
  filters: {},
  outcome: {},
  source: null,
  against: null,
  against_model: null,
  measure: "right",
  along: "round",
  by: "model_id",
  shared: true,
});
export const RUN_FILTERS = ["round", "model_id", "shop_id", "program_sha256", "model_options", "provider"];
export const RESULTS = ["failed", "none", "half", "flawed", "right", "ungraded"];
export const HARMS = ["danger", "price", "rule", "product", "other"];
export const AMOUNTS = ["cost", "wait", "slow_wait"];
export const UNGRADED = ["removed", ...AMOUNTS];
export const FEWEST = 6;
export const FEW = 20;
export const MOST_LINES = 4;
const PERSONS = "persons";
const PROVISIONAL = "provisional";
const Z = 1.959963984540054;

/** The data file ready for the other functions: see `open_data` in results_page/figures.py. rounds, sources: by key. */
export function openData(data) {
  const [rounds, sources] = [data.rounds, data.sources].map((lines) => {
    return new Map(lines.map((line, place) => [line.key, { ...line, place }]));
  });
  const runs = data.runs.map((run) => ({
    ...run,
    round: data.rounds[run.round].key,
    sources: run.sources.map((source) => data.sources[source].key),
  }));
  const names = Object.keys(data.answers);
  const answers = data.answers.run.map((_, place) => {
    const answer = Object.fromEntries(names.map((name) => [name, data.answers[name][place]]));
    const grades = answer.grades.map((grade) => ({ ...grade, source: data.sources[grade.source].key }));
    return { ...answer, grades, place };
  });
  const tests = new Map();
  const findTest = (run) => tests.get(JSON.stringify([run.round, run.model_id, run.shop_id]));
  runs.forEach((run, place) => {
    if (!findTest(run)) {
      const key = JSON.stringify([run.round, run.model_id, run.shop_id]);
      tests.set(key, { run, runs: [], sources: new Set(), asked: new Map() });
    }
    const test = findTest(run);
    test.runs.push(place);
    run.sources.forEach((source) => test.sources.add(source));
  });
  for (const answer of [...answers].sort((one, other) => one.run - other.run || one.attempt - other.attempt)) {
    addTo(findTest(runs[answer.run]).asked, answer.question, answer);
  }
  return { data, runs, answers, tests: [...tests.values()], rounds, sources };
}

/** The key of the last round of these tests, or null. */
export function findLastRound(book, tests) {
  const places = tests.map((test) => book.rounds.get(test.run.round).place);
  return places.length ? book.data.rounds[Math.max(...places)].key : null;
}

function addTo(lists, key, value) {
  if (!lists.has(key)) lists.set(key, []);
  lists.get(key).push(value);
}

/** The tests with the questions that the filters keep, but for the filters on what the answer became. */
export function keepTests(book, view) {
  const kinds = view.filters.question_kind;
  return book.tests
    .filter((test) => RUN_FILTERS.every((name) => isKept(view.filters[name], test.run[name])))
    .map((test) => ({ ...test, asked: new Map([...test.asked].filter(([, some]) => isKept(kinds, kindOf(some)))) }))
    .filter((test) => test.asked.size > 0);
}

export function isKept(values, value) {
  return !values?.length || values.includes(value);
}

function kindOf(answers) {
  return answers[0].question_kind;
}

/** The source that the reader chose, or the one of the last round with grades. null: no grade. */
export function findSource(book, view) {
  if (view.source !== null) return view.source;
  const runs = { ...view, filters: { ...view.filters, question_kind: [] } };
  const tests = keepTests(book, runs).filter((test) => test.sources.size > 0);
  const last = findLastRound(book, tests);
  const counts = new Map();
  for (const answer of tests.filter((test) => test.run.round === last).flatMap(listAnswersOf)) {
    for (const { source } of answer.grades) counts.set(source, (counts.get(source) ?? 0) + 1);
  }
  const order = ([key, count]) => {
    const { by, place } = book.sources.get(key);
    return [Number(by === PROVISIONAL), -count, place];
  };
  return [...counts].sort((one, other) => compareRanks(order(one), order(other)))[0]?.[0] ?? null;
}

function listAnswersOf(test) {
  return [...test.asked.values()].flat();
}

export function findGrade(answer, source) {
  return answer.grades.find((grade) => grade.source === source) ?? null;
}

/** What the answer became for this source of grades: one of RESULTS. */
export function readResult(answer, source) {
  if (answer.error) return "failed";
  const right = findGrade(answer, source)?.right ?? null;
  if (right === null) return "ungraded";
  return right ? "right" : ["none", "half", "flawed"][findGrade(answer, source).answered];
}

/** The faults that a reader named, the worst first. null: nobody read it, or its reader did not name them. */
export function readHarms(answer, source) {
  const grade = findGrade(answer, source);
  if (grade === null) return answer.error ? [] : null;
  return grade.harm && HARMS.filter((harm) => grade.harm.includes(harm));
}

/** Do the filters on what the answer became keep it? */
export function passes(answer, view, source) {
  const { result, harm, removed } = view.outcome;
  return (
    isKept(result, readResult(answer, source)) &&
    (!harm?.length || (readHarms(answer, source) ?? []).some((one) => harm.includes(one))) &&
    isKept(removed, answer.is_shortened)
  );
}

/** Did this source grade an answer of this test? Else a failure there says nothing alone. */
export function isGradedBy(test, source) {
  return test.sources.has(source);
}

/** The lines of one measure. See `make_chart` in results_page/figures.py for what it returns. */
export function makeChart(book, given) {
  const view = { ...VIEW, ...given };
  const { along, by, measure } = view;
  const isGraded = !UNGRADED.includes(measure) || along === "harm";
  const source = findSource(book, view);
  const counts = (test) => !isGraded || isGradedBy(test, source);
  const chart = { ask: null, source, series: null, round: null, lines: [] };
  let tests = keepTests(book, view);
  if (along !== "round" && tests.length) {
    chart.round = findLastRound(book, tests.some(counts) ? tests.filter(counts) : tests);
    tests = tests.filter((test) => test.run.round === chart.round);
  }
  const counted = tests.filter(counts);
  if (counted.length) chart.series = Math.min(...counted.map((test) => test.runs.length));
  const shared = along === "round" && view.shared ? findShared(counted, by) : null;
  const lines = new Map();
  for (const test of tests) {
    for (const [question, answers] of test.asked) {
      const name = readName(by, test, answers);
      if (shared && counts(test) && !shared.get(nameGroup(name, by)).has(question)) continue;
      if (!lines.has(name)) lines.set(name, new Map());
      addTo(lines.get(name), along === "harm" ? null : readName(along, test, answers), { question, test, answers });
    }
  }
  const places = [...lines.values()].flatMap((line) => [...line.values()]);
  if (places.some((some) => new Set(some.map(({ test }) => test.run.model_id)).size > 1)) {
    return { ...chart, ask: "one model" };
  }
  if (lines.size > MOST_LINES) return { ...chart, ask: "fewer lines" };
  for (const [name, line] of lines) {
    const points = [];
    let before = null;
    const findPlace = ([key]) => book.rounds.get(key).place;
    const inOrder = along === "round" ? [...line].sort((one, other) => findPlace(one) - findPlace(other)) : line;
    for (const [place, some] of inOrder) {
      for (const [at, what] of along === "harm" ? HARMS.map((harm) => [harm, harm]) : [[place, measure]]) {
        const point = { at, questions: some.length, ...measurePoint(some, what, view, source, chart.series) };
        const asked = new Set(some.filter(({ test }) => counts(test)).map(({ question }) => question));
        const isShown = point.value !== null;
        point.breaks = along === "round" && isShown && before !== null && !areSame(asked, before);
        if (isShown) before = asked;
        points.push(point);
      }
    }
    chart.lines.push({ name, points });
  }
  return chart;
}

function areSame(one, other) {
  return one.size === other.size && [...one].every((question) => other.has(question));
}

function readName(name, test, answers) {
  return name === "question_kind" ? kindOf(answers) : test.run[name];
}

function nameGroup(name, by) {
  return by === "program_sha256" ? null : name;
}

/** Map of a line to the questions that it has in each of its rounds. */
function findShared(tests, by) {
  const groups = new Map();
  for (const test of tests) {
    for (const [question, answers] of test.asked) {
      const group = nameGroup(readName(by, test, answers), by);
      if (!groups.has(group)) groups.set(group, new Map());
      addTo(groups.get(group), test.run.round, question);
    }
  }
  const keepShared = (rounds) => {
    const [first, ...others] = [...rounds.values()].map((questions) => new Set(questions));
    return new Set([...first].filter((question) => others.every((other) => other.has(question))));
  };
  return new Map([...groups].map(([group, rounds]) => [group, keepShared(rounds)]));
}

function measurePoint(some, measure, view, source, series) {
  if (AMOUNTS.includes(measure)) {
    const first = some.flatMap(({ answers }) => answers.filter((answer) => answer.attempt === 1));
    return { ...measureAmount(first, measure), drawn: some.length >= FEWEST };
  }
  const marks = some.map(({ test, answers }) => judge(test, answers, measure, view, source, series));
  const said = marks.filter((mark) => mark !== null);
  return {
    ...share(said.filter(({ isSo }) => isSo).length, said.length),
    ungraded: marks.length - said.length,
    persons: said.filter(({ byPerson }) => byPerson).length,
  };
}

function measureAmount(first, measure) {
  if (measure === "cost") {
    const costs = first.filter((one) => !one.error && one.cost_usd !== null).map((one) => one.cost_usd);
    const sum = costs.reduce((total, cost) => total + cost, 0);
    return { value: costs.length ? (1000 * sum) / costs.length : null, answers: costs.length };
  }
  const waits = first.map((one) => one.wait_seconds).sort((one, other) => one - other);
  return { value: waits.length ? findQuantile(waits, measure === "wait" ? 0.5 : 0.9) : null, answers: waits.length };
}

/** The value under which this part of the numbers is, on a straight line between the two nearest ones. */
function findQuantile(sorted, part) {
  const place = (sorted.length - 1) * part;
  const [low, high] = [sorted[Math.floor(place)], sorted[Math.ceil(place)]];
  return low + (high - low) * (place - Math.floor(place));
}

/** Is it so for this question, and did a person grade it? null when no grade says it. */
function judge(test, answers, measure, view, source, series) {
  const [first] = answers;
  if (measure === "removed") return { isSo: first.is_shortened && passes(first, view, source), byPerson: false };
  if (!isGradedBy(test, source)) return null;
  if (measure === "right" || measure === "not_right") {
    const result = readResult(first, source);
    if (result === "ungraded") return null;
    const isSo = (result === "right") === (measure === "right") && passes(first, view, source);
    return { isSo, byPerson: isByPerson(first, source) };
  }
  const looked = answers.filter((answer) => test.runs.slice(0, series).includes(answer.run));
  const isWanted = (harm) => measure === "harm" || harm === measure;
  const guilty = looked.filter((answer) => (readHarms(answer, source) ?? []).some(isWanted));
  if (!guilty.length && looked.some((answer) => readHarms(answer, source) === null)) return null;
  return {
    isSo: guilty.some((answer) => passes(answer, view, source)),
    byPerson: looked.some((answer) => isByPerson(answer, source)),
  };
}

export function isByPerson(answer, source) {
  return findGrade(answer, source)?.by === PERSONS;
}

/** A share of the questions with its Wilson interval at 95 %. */
export function share(seen, total) {
  if (!total) return { value: null, seen: 0, total: 0, low: null, high: null, text: null, drawn: false };
  const value = seen / total;
  const square = (Z * Z) / total;
  const middle = value + square / 2;
  const half = Z * Math.sqrt((value * (1 - value)) / total + square / (4 * total));
  const low = Math.max(0, (middle - half) / (1 + square));
  const high = Math.min(1, (middle + half) / (1 + square));
  return { value, seen, total, low, high, text: writeShare(seen, total, high), drawn: total >= FEWEST };
}

function writeShare(seen, total, high) {
  if (total < FEW) return `${seen} of ${total}`;
  if (seen === 0) return `0 of ${total}, up to ${Math.floor(100 * high + 0.5)} %`;
  const rounded = Math.floor((100 * seen) / total + 0.5);
  if (rounded === 0) return "<1 %";
  return rounded === 100 && seen < total ? ">99 %" : `${rounded} %`;
}

/** The places of the answers that all the filters keep, the worst first: each try, in each series. */
export function listAnswers(book, given) {
  const view = { ...VIEW, ...given };
  const source = findSource(book, view);
  return keepTests(book, view)
    .flatMap(listAnswersOf)
    .filter((answer) => passes(answer, view, source))
    .sort((one, other) => compareRanks(rank(one, source), rank(other, source)))
    .map((answer) => answer.place);
}

/** To sort from the worst to the best: the worst fault, then the result, then the order of the tables. */
export function rank(answer, source) {
  const [worst] = readHarms(answer, source) ?? [];
  const fault = worst === undefined ? HARMS.length : HARMS.indexOf(worst);
  return [fault, RESULTS.indexOf(readResult(answer, source)), answer.place];
}

export function compareRanks(one, other) {
  const place = one.findIndex((value, at) => value !== other[at]);
  return place < 0 ? 0 : one[place] - other[place];
}
