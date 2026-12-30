/* The address of one answer in the viewer of Inspect AI, from the page. */

/** logFile: the `log_file` of its run, an archive that the viewer holds as text. attempt: 1 for the first try. The last
 * 1 is for Inspect: it asks each question once. The name of a later try is the one of `write_sample` in
 * benchmarks/logs.py. */
export function linkToRecord(logFile, questionId, attempt) {
  const log = logFile.replace(/\.eval$/, ".json").split("/").map(encodeURIComponent).join("/");
  const name = attempt === 1 ? questionId : `${questionId} (try ${attempt})`;
  return `viewer/index.html#/logs/${log}/samples/sample/${encodeURIComponent(name)}/1`;
}
