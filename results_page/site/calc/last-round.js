/* What the last round that is not a repeat can show: how many questions it has, how well they tell a share, and their
 * languages.
 */

import { makeShare } from "./share.js";
import { leaveRepeats } from "./view.js";

/**
 * `points` is half of the range at 95% of a share of one half: the share whose range is the widest in total.
 * @param {Pick<import("../data/load.js").Data, "rounds" | "questions"> & { runs: { round: number }[], answers: { run: number[], question_index: number[] } }} data
 */
export function describeLastRound({ rounds, runs, questions, answers }) {
  const own = leaveRepeats({ rounds }, rounds, ({ key }) => key);
  const last = rounds.indexOf(own[own.length - 1]);
  const asked = new Set(answers.question_index.filter((_, index) => runs[answers.run[index]].round === last));
  const { low, high } = makeShare(asked.size / 2, asked.size);
  return {
    questions: asked.size,
    points: Math.round((100 * (Number(high) - Number(low))) / 2),
    languages: [...new Set([...asked].map((index) => questions[index].language))].sort(),
  };
}
