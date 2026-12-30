/* The address of one answer in the viewer of Inspect AI, from the page. */

/**
 * The last 1 of the address is for Inspect: it asks each question once. The name of a later try is the one of
 * `write_sample` in benchmarks/logs.py.
 * @param {string} logFile the `log_file` of its run, an archive that the viewer holds as text
 * @param {string} questionId
 * @param {number} attempt 1 for the first try
 */
export function linkToRecord(logFile, questionId, attempt) {
  const log = logFile
    .replace(/\.eval$/, ".json")
    .split("/")
    .map(encodeURIComponent)
    .join("/");
  const name = attempt === 1 ? questionId : `${questionId} (try ${attempt})`;
  return `viewer/index.html#/logs/${log}/samples/sample/${encodeURIComponent(name)}/1`;
}
