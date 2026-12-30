/* Reads data.json for the page: the data, or the reason why there are none. It never touches the page. */

/** The number of the form of data.json that this page reads: `FORMAT` of results_page/data.py. */
export const FORMAT = 1;

export const DATASET = "https://huggingface.co/datasets/sam-bot/priceblind-runs";

/** The sentence for each reason. A sentence that is not about a mismatch is followed by a link to the dataset. */
export const PROBLEMS = {
  mismatch: "This page and its data do not go together. Reload the page.",
  missing: "The rounds did not come.",
  unreadable: "The rounds came in a form that this page cannot read.",
};

/**
 * @param {(address: string) => Promise<Response>} fetchFile
 * @returns {Promise<{ data: any } | { problem: keyof typeof PROBLEMS }>}
 */
export async function loadData(fetchFile = (address) => fetch(address)) {
  let response;
  try {
    response = await fetchFile("data.json");
  } catch {
    return { problem: "missing" };
  }
  if (!response.ok) return { problem: "missing" };
  let data;
  try {
    data = await response.json();
  } catch {
    return { problem: "unreadable" };
  }
  return data?.format === FORMAT ? { data } : { problem: "mismatch" };
}
