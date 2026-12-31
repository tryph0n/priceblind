/* Reads data.json for the page: the data, or the reason why there are none. It never touches the page. */

/** The number of the form of data.json that this page reads: `FORMAT` of results_page/fields.py. */
export const FORMAT = 10;

/** data.json, made small with gzip and written as text in base64: `pack` of results_page/data.py says why. */
const FILE = "data.json.gz.txt";

/**
 * What an answer became, as `final_result` of the table answers says. Null on an answer: it has a grade that holds it,
 * or it came and has none. Null in a grade: a full answer, not cut, whose grader did not name the faults.
 * @typedef {"failed" | "right" | "flawed" | "half" | "wrong" | null} Result
 */

/**
 * The worst group of faults, as `final_fault_group` of the table answers says. Null on an answer: as for a result. Null
 * in a grade: the grader did not name the faults.
 * @typedef {"danger" | "price_or_rule" | "other" | "none" | null} FaultGroup
 */

/**
 * One grade of an answer.
 * @typedef {{ source: number, answered: number, harm: string[] | null, graded_by: string, result: Result, fault_group: FaultGroup }} Grade
 */

/**
 * One list for each column: the entry at an index is one answer.
 * @typedef {{ run: number[], question_index: number[], question_id: string[], attempt: number[], question_kind: string[], screen: (string | null)[], error: (string | null)[], cut: boolean[], cost_usd: (number | null)[], wait_seconds: (number | null)[], result: Result[], fault_group: FaultGroup[], message_languages: (string | null)[][], removed_sentences: string[][][], removed_reasons: string[][], grades: Grade[][] }} Answers
 */

/**
 * What changed for a model in a round since `since`, the last earlier round that asked it (null for its first).
 * @typedef {{ round: number, model_id: string, since: number | null, changed: { word: string, shop_id: string | null, before: string, after: string }[] }} Change
 */

/**
 * One measure, from results_page/measures.py, where `CALCULATIONS` says what each calculation is.
 * @typedef {{ key: string, label: string, unit: string, form: string, decimals: number, better: "higher" | "lower", needs_grade: boolean, calculation: "share_of_first" | "share_of_worst" | "mean_of_1000" | "middle" | "slowest_tenth", how: string, column: string, values: string[] }} Measure
 */

/**
 * What a chart can draw: `filter` is the key of the filter that gives the values, their words and their order.
 * @typedef {{ filter: string, label: string }} Way
 */

/**
 * With fewer questions than `fewest`, no point; than `few`, no percentage. `luck` is the limit of the sign test.
 * @typedef {{ fewest: number, few: number, most_lines: number, luck: number }} Limits
 */

/**
 * One filter, from results_page/measures.py. `reads` says what a choice changes: which questions are counted (run,
 * question), which answers are picked (answer), or which source of grades is read (grade, one value at a time).
 * @typedef {{ key: string, label: string, reads: "run" | "question" | "answer" | "grade", column: string, tabs: string[], is_more: boolean, meaning: string | null, values: { key: string, label: string }[] }} Filter
 */

/**
 * One run: one model, one shop, one series. `round` and `sources` are indexes in the lists of the data.
 * @typedef {{ run_id: string, repeat: number, round: number, model_id: string, shop_id: string, program_sha256: string, model_asked: string, model_pinned: boolean, api: string, effort: string, effort_by_default: string | null, other_options: string, timeout: number | null, provider: string, host: string | null, serving: string | null, served: string[], shop_sha256: string, questions_sha256: string, log_file: string, shop_language: string, sources: number[] }} Run
 */

/**
 * Who gave some of the grades. Two sources never share a figure.
 * @typedef {{ key: string, graded_by: "persons" | "graders" | "both" | "provisional", rule_sha256: string | null, grader: string | null }} Source
 */

/**
 * What the page reads of the data, for now. All the fields are described in `FIELDS` of results_page/fields.py.
 * @typedef {{ format: number, is_invented?: boolean, dataset_commit: string | null, rounds: { key: string, started_at: string, repeat: number }[], runs: Run[], sources: Source[], questions: { shop_id: string, question: string, question_key: string, language: string }[], answers: Answers, changes: Change[], measures: Measure[], filters: Filter[], along: (Way & { is_weakest_first: boolean })[], split_by: Way[], limits: Limits, words: { key: string, text: string }[] }} Data
 */

export const DATASET = "https://huggingface.co/datasets/sam-bot/priceblind-runs";

/** The sentence for each reason. A sentence that is not about a mismatch is followed by a link to the dataset. */
export const PROBLEMS = {
  mismatch: "This page and its data do not go together. Reload the page.",
  missing: "The rounds did not come.",
  unreadable: "The rounds came in a form that this page cannot read.",
};

/**
 * The data in the file of the site. It fails when the file is cut or damaged: gzip holds a sum of what it packs.
 * @param {Response} response
 */
async function unpack(response) {
  const text = atob(await response.text());
  const bytes = new Uint8Array(text.length);
  for (let index = 0; index < text.length; index += 1) bytes[index] = text.charCodeAt(index);
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
}

/**
 * Asks for a file of the site in the way of the preload of index.html, so that a browser takes the file that already
 * comes. With the usual way of `fetch` and `crossorigin` on the preload, WebKit downloads it twice.
 * @param {string} address
 */
function takePreloaded(address) {
  return fetch(address, { mode: "no-cors", credentials: "include" });
}

/**
 * @param {(address: string) => Promise<Response>} fetchFile
 * @returns {Promise<{ data: Data, problem?: undefined } | { problem: keyof typeof PROBLEMS, data?: undefined }>}
 */
export async function loadData(fetchFile = takePreloaded) {
  let response;
  try {
    response = await fetchFile(FILE);
  } catch {
    return { problem: "missing" };
  }
  if (!response.ok) return { problem: "missing" };
  /** @type {any} */
  let data;
  try {
    data = await unpack(response);
  } catch {
    return { problem: "unreadable" };
  }
  return data?.format === FORMAT ? { data } : { problem: "mismatch" };
}
