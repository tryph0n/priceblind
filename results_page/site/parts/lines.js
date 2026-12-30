/* What the form `lines` of results_page/charts.py needs, worked out from the figures and from the width. */

import { EDGE, findWidest, LEADING, showAxis, showPoint } from "./marks.js";
import { spreadBlocks, wrapName } from "./names.js";

/** @typedef {import("./marks.js").Sizes} Sizes */
/** @typedef {import("./marks.js").Measure} Measure */
/** @typedef {{ at: string, name: string, day?: string, changes?: string[] }} Round `changes`: since the one before */
/**
 * What the words under the rounds are, in some lines of text beside them. When the rounds only have marks, the sentence
 * that says what a mark is goes under them.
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
 * @property {import("./marks.js").Axis} axis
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
 * @returns {import("./marks.js").Layout}
 */
export function layLines({ rounds, lines, axis, chosen, meaning }, place, sizes, measure) {
  const names = lines.map((line) => layName(line, Math.max(84, Math.min(210, place * 0.34)), sizes, measure));
  const texts = axis.steps.map(({ text }) => text);
  const left = Math.ceil(findWidest(texts, measure)) + sizes.label_gap + EDGE;
  const beside = sizes.leader + BESIDE;
  const isExplained = meaning !== undefined && rounds.some(({ changes = [] }) => changes.length > 0);
  const besides = [...names.map((name) => name.width), isExplained ? findWidest(meaning.words, measure) : 0];
  const right = beside + Math.ceil(Math.max(...besides)) + 2;
  const width = Math.max(1, place - left - right);
  const leading = sizes.size * LEADING;
  const height = Math.max(
    sizes.least_height,
    names.reduce((sum, { rows }) => sum + rows * leading + GAP, 0),
  );
  const step = width / rounds.length;
  const points = lines.map((line, index) =>
    drawLine(line, (index - (lines.length - 1) / 2) * Math.min(7, step / lines.length)),
  );
  const places = { words: width + beside, mark: EDGE - left };
  const under = layRounds(
    rounds,
    isExplained ? { ...meaning, places } : null,
    { width, height, leading },
    sizes,
    measure,
  );
  const held = chosen && points[chosen.line].find(({ at }) => at === chosen.at);
  return {
    width,
    height,
    padding: { left, right, top: TOP, bottom: under.bottom },
    signals: {
      ...showAxis(axis),
      rounds: rounds.map(({ at }) => at),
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
 * The texts under the rounds. When the changes do not all fit, a mark says before which rounds something changed. When
 * the names do not fit, or are too many, only the first and the last round keep theirs, without a day. The first one
 * goes too when the two would touch.
 * @param {Round[]} rounds
 * @param {(Meaning & { places: { words: number, mark: number } }) | null} meaning with the left of its two texts
 * @param {Plot} plot
 * @param {Sizes} sizes
 * @param {Measure} measure
 */
function layRounds(rounds, meaning, { width, height, leading }, sizes, measure) {
  const step = width / rounds.length;
  const widths = rounds.map(({ name }) => measure(name, sizes.strong));
  const dates = rounds.map(({ day = "" }) => day);
  const hasNames = rounds.length <= MOST_NAMED && Math.max(...widths, findWidest(dates, measure)) + 10 <= step;
  const changed = rounds.flatMap(({ changes = [] }) => changes);
  const y = height + leading;
  const days = hasNames ? rounds.map(({ at, day = "" }) => ({ at, text: day, y_px: y + leading })) : [];
  if (hasNames && findWidest(changed, measure) + 10 <= step) {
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
  const apart = step * last - (widths[first] + widths[last]) / 2;
  const ends = apart > 10 ? [first, last] : [last];
  const under = hasNames ? leading : 0;
  return {
    bottom: (meaning ? 2.75 : 1.5) * leading + under + 6,
    data: {
      marks: rounds.filter(({ changes = [] }) => changes.length > 0).map(({ at }) => ({ at })),
      round_names: (hasNames ? rounds : ends.map((index) => rounds[index])).map(({ at, name }) => ({
        at,
        text: name,
        y_px: y + 6,
      })),
      days: days.map((day) => ({ ...day, y_px: day.y_px + 6 })),
      changes: [],
      meaning: meaning ? [{ text: meaning.mark, x_px: meaning.places.mark, y_px: y + 1.25 * leading + under + 6 }] : [],
    },
  };
}
