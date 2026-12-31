/* Reads a file of data of the site: JSON made small with gzip and written as text in base64. `pack` of
 * results_page/data.py says why.
 */

/** @typedef {(address: string) => Promise<Response>} Fetch */

/**
 * The data in the file. It fails when the file is cut or damaged: gzip holds a sum of what it packs.
 * @param {Response} response
 */
async function unpack(response) {
  const text = atob(await response.text());
  const bytes = new Uint8Array(text.length);
  for (let index = 0; index < text.length; index += 1) bytes[index] = text.charCodeAt(index);
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
}

/**
 * Asks for a file of the site in the way of the preload of a page, so that a browser takes the file that already comes.
 * With the usual way of `fetch` and `crossorigin` on the preload, WebKit downloads it twice.
 * @param {string} address
 */
function takePreloaded(address) {
  return fetch(address, { mode: "no-cors", credentials: "include" });
}

/**
 * The data of a file, or the reason why there are none: the site has no such file (absent), it did not come (missing),
 * it is cut or damaged (unreadable), or it has the form of another version of the page (mismatch).
 * @param {string} file
 * @param {number} format the number of the form that the page reads
 * @param {Fetch} [fetchFile]
 * @returns {Promise<{ data: any, problem?: undefined } | { problem: "absent" | "missing" | "unreadable" | "mismatch", data?: undefined }>}
 */
export async function loadPacked(file, format, fetchFile = takePreloaded) {
  let response;
  try {
    response = await fetchFile(file);
  } catch {
    return { problem: "missing" };
  }
  if (!response.ok) return { problem: response.status === 404 ? "absent" : "missing" };
  let data;
  try {
    data = await unpack(response);
  } catch {
    return { problem: "unreadable" };
  }
  return data?.format === format ? { data } : { problem: "mismatch" };
}
