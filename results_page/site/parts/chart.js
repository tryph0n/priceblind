/* A chart: a form of site/charts/, which results_page/charts.py writes, drawn with the figures of the page.
 *
 * The library is loaded by the first chart, or earlier by a screen that will draw one. The module that lays a form out
 * comes at the same time, because the opening of the page has no use for it. Vega makes functions from the
 * texts of a form, which the policy of the page refuses, so it reads these texts with the interpreter. The colours are
 * names of styles/tokens.css: the browser changes them with the theme, and nothing is drawn again.
 */

import { el, loadInHead } from "./dom.js";

/** @typedef {{ form: "lines", label: string } & import("./lines.js").Lines} LinesFigures */
/** @typedef {{ form: "shops", label: string } & import("./shops.js").Shops} ShopsFigures */
/** @typedef {LinesFigures | ShopsFigures} Figures `label`: what the chart shows, for a person who does not see it */
/** @typedef {any} View a view of Vega, whose types are not in the page */
/** @typedef {import("./form.js").Sizes} Sizes */
/** @typedef {(figures: any, width: number, sizes: Sizes, measure: import("./names.js").Measure) => import("./form.js").Layout} Lay */
/** @typedef {{ view: View, lay: Lay, sizes: Sizes, measure: import("./names.js").Measure }} Opened */

export const NOT_DRAWN = "The chart could not be drawn. Reload the page to try again.";
export const LOADING = "Loading the chart";
const COLOURS = { text: "var(--text)", quiet: "var(--quiet)", grid: "var(--grid)", page: "var(--page)" };
/** @type {Record<Figures["form"], () => Promise<Lay>>} */
const LAYOUTS = {
  lines: async () => (await import("./lines.js")).layLines,
  shops: async () => (await import("./shops.js")).layShops,
};
const findFile = (/** @type {string} */ path) => new URL(`../${path}`, import.meta.url).href;

/** @type {Promise<any> | undefined} */
let library;

/**
 * Ask for the library and the layout of the lines, for a chart that comes later. A failure says nothing here: the first
 * chart asks again, and gives the sentence.
 */
export function prepareLibrary() {
  Promise.all([findLibrary(), LAYOUTS.lines()]).catch(() => {});
}

/**
 * A chart that stays from one drawing of the page to the next, so that its figures never leave the screen.
 * @param {string} name the class of its place
 * @returns {(figures: Figures) => HTMLElement} its place, with these figures, always in the same form
 */
export function keepChart(name) {
  /** @type {{ place: HTMLElement, redraw: (figures: Figures) => void } | undefined} */
  let kept;
  return (figures) => {
    if (kept) kept.redraw(figures);
    else {
      const place = el("div", { class: name });
      kept = { place, redraw: drawChart(place, figures) };
    }
    return kept.place;
  };
}

/**
 * Draw these figures in a place, and again each time that its width changes. A sentence is there until the first drawing.
 * A chart that cannot be drawn gives another one in its place. That one stays until the page is loaded again, whatever
 * the next figures are.
 * @param {HTMLElement} place an element whose width the page decides. The page can take it away and put it back
 * @param {Figures} figures
 * @returns {(figures: Figures) => void} draws other figures in the same form
 */
export function drawChart(place, figures) {
  const box = el("div", { class: "chart" });
  const loading = el("p", { class: "loading" }, LOADING);
  place.replaceChildren(loading, box);
  let present = figures;
  let width = 0;
  /** @type {Opened | undefined} */
  let opened;
  const giveUp = (/** @type {unknown} */ problem) => {
    console.error(problem);
    opened = undefined;
    place.replaceChildren(el("p", { role: "alert" }, NOT_DRAWN));
  };
  const draw = async () => {
    width = box.clientWidth;
    if (!opened || width === 0) return;
    const drawn = present;
    try {
      await showFigures(opened, drawn, width);
    } catch (problem) {
      return giveUp(problem);
    }
    if (drawn !== present) return; // the label of an older choice never comes over that of the newer one
    // The label comes once these figures are drawn, so a chart that is found by its label shows them.
    box.setAttribute("aria-label", drawn.label);
    loading.remove();
  };
  const followWidth = () => {
    if (box.clientWidth !== width) draw();
  };
  // A drawing changes the height of the box. Done in the notice itself, it is an error of the page in WebKit.
  const watch = new ResizeObserver(() => requestAnimationFrame(followWidth));
  openForm(figures.form, box)
    .then((made) => {
      opened = made;
      draw();
      watch.observe(box);
    })
    .catch(giveUp);
  return (changed) => {
    present = changed;
    // After the page has put its elements in place, and before the browser shows them: the old lines are never seen.
    queueMicrotask(draw);
  };
}

/**
 * @param {Opened} opened
 * @param {Figures} figures
 * @param {number} width
 */
async function showFigures({ view, lay, sizes, measure }, figures, width) {
  const layout = lay(figures, width, sizes, measure);
  view.width(layout.width).height(layout.height).padding(layout.padding);
  for (const [name, value] of Object.entries({ ...COLOURS, ...layout.signals })) view.signal(name, value);
  for (const [name, rows] of Object.entries(layout.data)) view.data(name, rows);
  await view.runAsync();
}

/**
 * A view of this form in the box, with no figure yet.
 * @param {Figures["form"]} name
 * @param {HTMLElement} box
 * @returns {Promise<Opened>}
 */
async function openForm(name, box) {
  const [{ vega, vegaLite, expressionInterpreter }, form, lay] = await Promise.all([
    findLibrary(),
    loadForm(name),
    LAYOUTS[name](),
  ]);
  /** @type {any} */
  const sizes = Object.fromEntries(form.params.map((/** @type {any} */ param) => [param.name, param.value]));
  const font = getComputedStyle(box).fontFamily;
  const pen = /** @type {CanvasRenderingContext2D} */ (document.createElement("canvas").getContext("2d"));
  const describeFont = (weight = 400) => `${weight} ${sizes.size}px ${font}`;
  // The widths are those of the font of the page. Without it, the texts are in another one, and it is measured.
  await Promise.allSettled([400, sizes.strong].map((weight) => document.fonts.load(describeFont(weight))));
  const { spec } = vegaLite.compile(form, { config: { font } });
  const parsed = vega.parse(spec, null, { ast: true });
  // Vega only writes an error of a drawing in the console. Thrown here, it makes `runAsync` fail.
  const logger = vega.logger(vega.Warn);
  logger.error = (/** @type {unknown} */ problem) => {
    throw problem;
  };
  const view = new vega.View(parsed, { expr: expressionInterpreter, renderer: "svg", container: box, logger });
  box.setAttribute("role", "img");
  box.removeAttribute("aria-roledescription");
  return {
    view,
    lay,
    sizes,
    measure: (text, weight) => {
      pen.font = describeFont(weight);
      return pen.measureText(text).width;
    },
  };
}

/** @param {string} name */
async function loadForm(name) {
  const served = await fetch(findFile(`charts/${name}.json`));
  if (!served.ok) throw new Error(`charts/${name}.json: ${served.status}`);
  return served.json();
}

/** The library, loaded once. After a failure, the next call loads it again. */
function findLibrary() {
  library ??= loadLibrary().catch((problem) => {
    library = undefined;
    throw problem;
  });
  return library;
}

/**
 * Each file needs the one before. The first two are not modules: they leave `vega` and `vegaLite` on the window. They are
 * asked for together, and run in this order.
 */
async function loadLibrary() {
  await Promise.all(["vendor/vega.min.js", "vendor/vega-lite.min.js"].map(loadScript));
  const { expressionInterpreter } = await import(findFile("vendor/vega-interpreter.js"));
  const { vega, vegaLite } = /** @type {any} */ (globalThis);
  return { vega, vegaLite, expressionInterpreter };
}

/** @param {string} path */
function loadScript(path) {
  const script = /** @type {HTMLScriptElement} */ (el("script", { src: findFile(path) }));
  script.async = false; // keeps the order of the scripts
  return loadInHead(script);
}
