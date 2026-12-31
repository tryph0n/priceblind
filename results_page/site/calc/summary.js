/* What the data say of their size. It uses no page, so a test runs it with Node. */

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/**
 * "5 Jan 2027", or "5 Jan" without its year, in UTC: a round has one date for every visitor, wherever they are.
 * @param {string} time
 * @param {boolean} [hasYear]
 */
export function formatDay(time, hasYear = true) {
  const day = new Date(time);
  const short = `${day.getUTCDate()} ${MONTHS[day.getUTCMonth()]}`;
  return hasYear ? `${short} ${day.getUTCFullYear()}` : short;
}

/**
 * The number of rounds and of models, and the days of the first and of the last round.
 * @param {import("../data/load.js").Data} data
 */
export function summarise(data) {
  const models = new Set(data.runs.map((run) => run.model_id));
  const [first, ...others] = data.rounds.map((round) => formatDay(round.started_at));
  return { rounds: data.rounds.length, models: models.size, first, last: others.at(-1) ?? first };
}
