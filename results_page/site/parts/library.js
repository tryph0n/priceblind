/* The chart library: two files of vendor/, loaded once, by the first chart or earlier for a chart that comes. */

import { el, loadInHead } from "./dom.js";

const findFile = (/** @type {string} */ name) => new URL(`../vendor/${name}`, import.meta.url).href;

/** @type {Promise<any> | undefined} */
let library;

/** The library, loaded once. After a failure, the next call loads it again. */
export function findLibrary() {
  library ??= loadLibrary().catch((problem) => {
    library = undefined;
    throw problem;
  });
  return library;
}

/** Ask for the library, for a chart that comes later. A failure says nothing here: the chart asks again, and says it. */
export function prepareLibrary() {
  findLibrary().catch(() => {});
}

/**
 * The interpreter needs Vega, which is not a module: it leaves `vega` on the window. Both files are asked for together,
 * and the browser keeps the interpreter until its `import`.
 */
async function loadLibrary() {
  const interpreter = findFile("vega-interpreter.js");
  document.head.append(el("link", { rel: "modulepreload", href: interpreter }));
  await loadInHead(el("script", { src: findFile("vega.min.js") }));
  const { expressionInterpreter } = await import(interpreter);
  const { vega } = /** @type {any} */ (globalThis);
  return { vega, expressionInterpreter };
}
