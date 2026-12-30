/* What the form `lines` of results_page/charts.py needs, worked out from the figures and from the width. */

import { EDGE, findWidest, LEADING, showAxis, showPoint } from "./form.js";
import { spreadBlocks, wrapName } from "./names.js";

/** @typedef {import("./form.js").Sizes} Sizes */
/** @typedef {import("./form.js").Measure} Measure */
/** @typedef {{ at: string, name: string, day?: string, changes?: string[] }} Round `changes`: since the one before */
/**
 * What the words under the rounds are, in some lines of text beside them. When the rounds only have marks, these words
 * take no width, and the sentence that says what a mark is goes under the rounds.
 * @typedef {{ words: string[], mark: string }} Meaning
 */

/**
 * @typedef {object} Line one model
 * @property {string} name
 * @property {string} text its last figure, as it is written after the name
 * @property {number} look its place in LOOKS
 * @property {boolean} [dashed]
 * @property {{ at: string, value: number, low?: number | null, high?: number | null, hollow?: boolean, breaks?: boolean }[]} points
 *   in the order of the rounds, one at least. `breaks`: no line comes from the point before
 */

/**
 * @typedef {object} Lines
 * @property {Round[]} rounds in their order
 * @property {Line[]} lines
 * @property {import("./form.js").Axis} axis
 * @property {{ line: number, at: string, byReader: boolean }} [chosen] the point that shows its range
 * @property {Meaning} [meaning] of the changes. It is written only when a round has some
 */

const BESIDE = 6; // from the thin line at the end of a line to its name
const GAP = 4; // between two names
const TOP = 16; // over the plot, for half a ring
const MOST_NAMED = 12; // with more rounds, the words under them are too many to read, whatever the width

/**
 * @param {Lines} figures
 * @param {number} place the width of the place of the chart
 * @param {Sizes} sizes
 * @param {Measure} measure
 * @returns {import("./form.js").Layout}
 */
export function layLines({ rounds, lines, axis, chosen, meaning }, place, sizes, measure) {
  const names = lines.map((line) => layName(line, Math.max(84, Math.min(210, place * 0.34)), sizes, measure));
  const texts = axis.steps.map(({ text }) => text);
  const left = Math.ceil(findWidest(texts, measure)) + sizes.label_gap + EDGE;
  const beside = sizes.leader + BESIDE;
  const isExplained = meaning !== undefined && rounds.some(({ changes = [] }) => changes.length > 0);
  const widest = Math.max(...names.map((name) => name.width));
  const findWidth = (/** @type {number} */ most) => Math.max(1, place - left - beside - Math.ceil(most) - 2);
  const besideWords = findWidth(Math.max(widest, isExplained ? findWidest(meaning.words, measure) : 0));
  const hasWords = fitWords(rounds, besideWords / rounds.length, sizes, measure);
  const width = hasWords ? besideWords : findWidth(widest);
  const leading = sizes.size * LEADING;
  const height = Math.max(
    sizes.least_height,
    names.reduce((sum, { rows }) => sum + rows * leading + GAP, 0),
  );
  const step = width / rounds.length;
  // From the point of a line to that of the next one, in a round. Between two rounds it is twice as long, or more: else
  // the point of the next round is as near as the one of the same round, and covers it.
  const apart = Math.min(7, step / (lines.length + 1));
  const points = lines.map((line, index) => drawLine(line, (index - (lines.length - 1) / 2) * apart));
  const places = { words: width + beside, mark: EDGE - left, widest: place - 2 * EDGE };
  const under = layRounds(
    rounds,
    isExplained ? { ...meaning, places } : null,
    { width, height, leading, hasWords },
    sizes,
    measure,
  );
  const held = chosen && points[chosen.line].find(({ at }) => at === chosen.at);
  return {
    width,
    height,
    padding: { left, right: Math.max(0, place - left - width), top: TOP, bottom: under.bottom },
    signals: {
      ...showAxis(axis),
      rounds: rounds.map(({ at }) => at),
      apart,
      band: chosen?.byReader ? "var(--chosen-band)" : "var(--shown-band)",
      ring: chosen?.byReader ? "var(--chosen)" : "var(--shown)",
    },
    data: {
      points: points.flat(),
      chosen: held ? [held] : [],
      ...placeNames(names, points, axis.limits, { width, height, leading }, width + beside),
      ...under.data,
    },
  };
}

/** @typedef {{ lines: string[], rows: number, width: number, text: string, x: number }} Name */
/** @typedef {{ width: number, height: number, leading: number }} Plot `leading`: the height of a line of text */

/**
 * The name of a line, cut in lines of text, and its figure: after the last one, or under it.
 * @param {Line} line
 * @param {number} most
 * @param {Sizes} sizes
 * @param {Measure} measure
 * @returns {Name}
 */
function layName({ name, text }, most, sizes, measure) {
  const lines = wrapName(name, most, measure);
  const figure = measure(text, sizes.strong);
  const after = measure(`${lines[lines.length - 1]} `);
  const fits = after + figure <= most;
  const x = fits ? after : 0;
  const width = Math.max(findWidest(lines, measure), x + figure);
  return { lines, rows: lines.length + (fits ? 0 : 1), width, text, x };
}

/**
 * The rows of the points of a line. A new path begins where the line breaks.
 * @param {Line} line
 * @param {number} aside
 */
function drawLine({ name, look, dashed, points }, aside) {
  let part = 0;
  return points.map(({ at, value, low, high, hollow, breaks }) => {
    if (breaks) part += 1;
    const path = `${look} ${part} ${name}`;
    return { at, value, low, high, aside, path, dash: dashed ? [5, 4] : [], ...showPoint(look, hollow) };
  });
}

/**
 * The names at the right of the plot, each one joined to the last point of its line.
 * @param {Name[]} names
 * @param {ReturnType<typeof drawLine>[]} points
 * @param {[number, number]} limits
 * @param {Plot} plot
 * @param {number} x the left of the names
 */
function placeNames(names, points, [low, high], { height, leading }, x) {
  const lasts = points.map((drawn) => drawn[drawn.length - 1]);
  const middles = spreadBlocks(
    names.map(({ rows }, index) => ({
      wanted: (height * (high - lasts[index].value)) / (high - low),
      height: rows * leading + GAP,
    })),
    height,
  );
  const tops = middles.map((middle, index) => middle - ((names[index].rows - 1) * leading) / 2);
  return {
    ends: lasts.map((last, index) => ({ ...last, name_value: high - (middles[index] * (high - low)) / height })),
    names: names.flatMap(({ lines }, index) =>
      lines.map((text, row) => ({ text, x_px: x, y_px: tops[index] + row * leading })),
    ),
    figures: names.map(({ text, x: after, rows }, index) => ({
      text,
      x_px: x + after,
      y_px: tops[index] + (rows - 1) * leading,
    })),
  };
}

/**
 * Do the names of the rounds fit under them, each with its day?
 * @param {Round[]} rounds
 * @param {number} step
 * @param {Sizes} sizes
 * @param {Measure} measure
 */
function fitNames(rounds, step, sizes, measure) {
  const names = rounds.map(({ name }) => name);
  const days = rounds.map(({ day = "" }) => day);
  const widest = Math.max(findWidest(names, measure, sizes.strong), findWidest(days, measure));
  return rounds.length <= MOST_NAMED && widest + 10 <= step;
}

/** @type {typeof fitNames} And the words of their changes too? */
function fitWords(rounds, step, sizes, measure) {
  const words = rounds.flatMap(({ changes = [] }) => changes);
  return fitNames(rounds, step, sizes, measure) && findWidest(words, measure) + 10 <= step;
}

/**
 * The texts under the rounds. When the changes do not all fit, a mark says before which rounds something changed. When
 * the names do not fit, or are too many, only the first and the last round keep theirs, without a day. The first one
 * goes too when the two would touch.
 * @param {Round[]} rounds
 * @param {(Meaning & { places: { words: number, mark: number, widest: number } }) | null} meaning with the left of its
 *   two texts, and the width that the second one can have
 * @param {Plot & { hasWords: boolean }} plot `hasWords`: the changes fit
 * @param {Sizes} sizes
 * @param {Measure} measure
 */
function layRounds(rounds, meaning, { width, height, leading, hasWords }, sizes, measure) {
  const step = width / rounds.length;
  const hasNames = fitNames(rounds, step, sizes, measure);
  const y = height + leading;
  const days = hasNames ? rounds.map(({ at, day = "" }) => ({ at, text: day, y_px: y + leading })) : [];
  if (hasWords) {
    const rows = [meaning?.words ?? [], ...rounds.map(({ changes = [] }) => changes)].map(({ length }) => length);
    const findRow = (/** @type {number} */ row) => y + (2 + row) * leading + 6;
    return {
      bottom: (2.5 + Math.max(...rows)) * leading + 6,
      data: {
        marks: [],
        round_names: rounds.map(({ at, name }) => ({ at, text: name, y_px: y })),
        days,
        changes: rounds.flatMap(({ at, changes = [] }) =>
          changes.map((text, row) => ({ at, text, y_px: findRow(row) })),
        ),
        meaning: (meaning?.words ?? []).map((text, row) => ({ text, x_px: meaning?.places.words, y_px: findRow(row) })),
      },
    };
  }
  const [first, last] = [0, rounds.length - 1];
  const apart =
    step * last - (measure(rounds[first].name, sizes.strong) + measure(rounds[last].name, sizes.strong)) / 2;
  const ends = apart > 10 ? [first, last] : [last];
  const under = hasNames ? leading : 0;
  const sentence = meaning ? wrapName(meaning.mark, meaning.places.widest, measure) : [];
  return {
    bottom: (sentence.length === 0 ? 1.5 : 1.75 + sentence.length) * leading + under + 6,
    data: {
      marks: rounds.filter(({ changes = [] }) => changes.length > 0).map(({ at }) => ({ at })),
      round_names: (hasNames ? rounds : ends.map((index) => rounds[index])).map(({ at, name }) => ({
        at,
        text: name,
        y_px: y + 6,
      })),
      days: days.map((day) => ({ ...day, y_px: day.y_px + 6 })),
      changes: [],
      meaning: sentence.map((text, row) => ({
        text,
        x_px: meaning?.places.mark,
        y_px: y + (1.25 + row) * leading + under + 6,
      })),
    },
  };
}
