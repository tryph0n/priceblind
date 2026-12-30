/* What the data say of their size, in words. It uses no page, so a test runs it with Node. */

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/**
 * "5 Jan 2027", in UTC: a round has one date for every visitor, wherever they are.
 * @param {string} time
 */
export function formatDay(time) {
  const day = new Date(time);
  return `${day.getUTCDate()} ${MONTHS[day.getUTCMonth()]} ${day.getUTCFullYear()}`;
}

/**
 * The number of rounds and of models, and the days of the first and of the last round.
 * @param {import("../data/load.js").Data} data
 */
export function summarise(data) {
  const models = new Set(data.runs.map((run) => run.model_id));
  const days = data.rounds.map((round) => formatDay(round.started_at));
  return { rounds: data.rounds.length, models: models.size, first: days[0], last: days.at(-1) };
}

/**
 * "8 rounds so far, from 5 Jan 2027 to 16 Mar 2027, and 5 models."
 * @param {import("../data/load.js").Data} data
 */
export function describeSize(data) {
  const { rounds, models, first, last } = summarise(data);
  const of = `${models} ${models === 1 ? "model" : "models"}`;
  if (rounds === 1) return `One round so far, ${first}, and ${of}.`;
  return `${rounds} rounds so far, from ${first} to ${last}, and ${of}.`;
}
