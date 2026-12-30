/* Runs functions of the real files of the page in Node, for the tests in Python (tests/page_bridge.py).
 *
 * It holds no case and no expected value. It reads on its input {data, calls}:
 *   data   the data of the page, as JSON, or none. It is prepared once, with `openData`, because prepared data do not
 *          pass as JSON.
 *   calls  a list of {file, function, args, opened}: the file is a path in results_page/site. With `opened`, the
 *          prepared data go first in the arguments. Without `args`, the export is given as it is, for a value.
 * An argument {"$fetch": {status, body}} becomes a function that answers this, and {"$fetch": "refused"} one that
 * fails as a request does when the network is down, for the functions that take `fetch`.
 *
 * It writes {results}, the result of each call (a promise is waited for), in the same order. A file or a function that
 * is missing stops it with a message that names both.
 */

import { readFileSync } from "node:fs";

import { openData } from "../results_page/site/data/opened.js";

const SITE = "../results_page/site/";

function makeFetch(served) {
  return async () => {
    if (served === "refused") throw new TypeError("fetch failed");
    return new Response(served.body, { status: served.status });
  };
}

function readArgument(argument) {
  const served = argument !== null && typeof argument === "object" ? argument.$fetch : undefined;
  return served === undefined ? argument : makeFetch(served);
}

async function findExport({ file, function: name }) {
  let loaded;
  try {
    loaded = await import(SITE + file);
  } catch (problem) {
    throw new Error(`page_bridge: cannot load ${file} (${problem.message})`);
  }
  if (!(name in loaded)) throw new Error(`page_bridge: ${file} has no export ${name}`);
  return loaded[name];
}

const { data, calls } = JSON.parse(readFileSync(0, "utf8"));
const opened = data === null ? null : openData(data);
const results = [];
for (const call of calls) {
  const found = await findExport(call);
  if (!call.args) {
    results.push(found);
    continue;
  }
  const args = call.args.map(readArgument);
  results.push(await found(...(call.opened ? [opened, ...args] : args)));
}

// JSON turns NaN, Infinity and undefined into null, which a test could take for "no figure": refuse them instead.
function refuseUnsendable(key, value) {
  if (value === undefined || (typeof value === "number" && !Number.isFinite(value))) {
    throw new Error(`page_bridge: a result holds ${value}${key ? ` at "${key}"` : ""}, which JSON cannot carry`);
  }
  return value;
}

process.stdout.write(JSON.stringify({ results }, refuseUnsendable));
