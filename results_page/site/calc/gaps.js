/* Why a line has no point at a place of the chart. Without a reason, a visitor takes a gap for a fault of the page. */

import { keepCells, readColumn } from "./cells.js";
import { findPoint, makeChart } from "./points.js";
import { findFilter, findMeasure } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./points.js").Chart} Chart */
/** @typedef {import("./view.js").View} View */

/**
 * - "not asked": the line has no question there.
 * - "other grader": only another source graded its answers there.
 * - "no grade": nobody graded them.
 * - "not common": none of its questions there is in all its rounds.
 * - "no common grade": some of its questions there are graded, and none of these is in all its rounds.
 * - "no value": no answer has a cost or a wait.
 * - "few": it has a figure, of too few questions for a point.
 * @typedef {"not asked" | "other grader" | "no grade" | "not common" | "no common grade" | "no value" | "few"} Reason
 */
/** @typedef {{ line: string, at: string, why: Reason }} Gap */

/**
 * Each place where a line has no point drawn. A line without a common question is not in the chart, so the caller names
 * the lines that the visitor asked for.
 * @param {Opened} opened
 * @param {View} view the one of the chart
 * @param {Chart} chart
 * @param {{ lines: string[], places: string[] }} shown the lines, and the places where a point can be
 * @returns {Gap[]}
 */
export function listGaps(opened, view, chart, { lines, places }) {
  const { data } = opened;
  const [split, along] = [view.split_by, view.along].map((key) => findFilter(data, key));
  const { needs_grade } = findMeasure(data, view.measure);
  const cells = keepCells(opened, view.filters).filter(({ run }) => chart.round === null || run.round === chart.round);
  // The chart with all the questions, made only when a common question has no grade.
  /** @type {Chart | null} */
  let whole = null;
  const hasFigureAlone = (/** @type {string} */ line, /** @type {string} */ at) => {
    whole ??= makeChart(opened, { ...view, all_questions: true });
    return (findPoint(whole, { line, at })?.total ?? 0) > 0;
  };
  const findWhy = (/** @type {string} */ line, /** @type {string} */ at) => {
    const point = findPoint(chart, { line, at });
    if (point && point.total > 0) return point.drawn ? null : "few";
    const here = cells.filter((cell) =>
      [...cell.asked.values()].some(
        ([first]) => readColumn(split, cell, first) === line && readColumn(along, cell, first) === at,
      ),
    );
    if (here.length === 0) return "not asked";
    if (!needs_grade) return point ? "no value" : "not common";
    if (here.some(({ sources }) => sources.has(chart.source ?? ""))) {
      if (!point) return "not common";
      return hasFigureAlone(line, at) ? "no common grade" : "no grade";
    }
    return here.some(({ sources }) => sources.size > 0) ? "other grader" : "no grade";
  };
  return lines.flatMap((line) =>
    places.flatMap((at) => {
      const why = findWhy(line, at);
      return why === null ? [] : [{ line, at, why: /** @type {Reason} */ (why) }];
    }),
  );
}
