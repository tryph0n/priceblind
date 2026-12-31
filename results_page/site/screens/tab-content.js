/* What each tab shows, which the page loads when the tab opens: this is the only place that asks for it. The opening has
 * the rest, so that a visitor who has a choice to make can make it at once: the header, and the column of the choices.
 */

import { afterDrawing, el, keepFocus, loadInHead } from "../parts/dom.js";
import { say } from "../parts/words.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/state.js").Tab} Tab */
/** @typedef {import("../state/store.js").Show} Show */

/**
 * A tab, the tables, which Explore shows under its chart, the numbers, which it shows in place of its chart, the
 * comparison, which Answers shows in place of its list, or what a reader takes away, under each view.
 * @typedef {Tab | "tables" | "numbers" | "comparison" | "take_away"} Name
 */

/**
 * What the module of a tab gives. `prepare` asks for what its first drawing needs more, for a visitor who still has a
 * choice to make. `sayQuestions` is what a screen reader hears after the link to the other set of questions.
 * @typedef {object} Content
 * @property {(opened: Opened, state: State, show: Show) => Node[]} draw
 * @property {() => void} [prepare]
 * @property {(opened: Opened, state: State) => string} [sayQuestions]
 */

// results_page/weights.py reads these lines, to weigh what each tab adds.
/** @type {Record<Name, { code: () => Promise<Content>, styles: string[] }>} */
const LATER = {
  explore: {
    code: () => import("./explore.js"),
    styles: [
      "../styles/signs.css",
      "../styles/explore.css",
      "../styles/pick-list.css",
      "../styles/figure-table.css",
      "../styles/kinds.css",
    ],
  },
  tables: { code: () => import("./tables.js"), styles: ["../styles/costs.css", "../styles/measures.css"] },
  numbers: { code: () => import("./numbers.js"), styles: ["../styles/numbers.css"] },
  answers: {
    code: () => import("./answers.js"),
    styles: ["../styles/signs.css", "../styles/answers.css", "../styles/answer.css"],
  },
  data: { code: () => import("./dataset.js"), styles: ["../styles/dataset.css"] },
  comparison: {
    code: () => import("./comparison.js"),
    styles: ["../styles/comparison.css", "../styles/pick-list.css"],
  },
  take_away: {
    code: () => import("./take-away.js"),
    styles: ["../styles/take-away.css"],
  },
};

/** @type {Map<Name, Promise<Content>>} */
const asked = new Map();
/** @type {Map<Name, Content>} */
const here = new Map();

/**
 * Ask for the content of a tab, once. After a failure, the next call asks again.
 * @param {Name} name
 */
export function loadTab(name) {
  const before = asked.get(name);
  if (before) return before;
  const { code, styles } = LATER[name];
  const files = styles.map((path) => new URL(path, import.meta.url).href);
  const loading = Promise.all([
    code(),
    ...files.map((href) => loadInHead(el("link", { rel: "stylesheet", href }))),
  ]).then(([content]) => {
    here.set(name, content);
    return content;
  });
  asked.set(name, loading);
  loading.catch(() => asked.delete(name));
  return loading;
}

/**
 * Ask for the content of a tab once the page is drawn, for a choice that comes later. A failure says nothing here: the
 * first drawing asks again, and gives the sentence.
 * @param {Name} name
 */
export function prepareTab(name) {
  afterDrawing(() =>
    loadTab(name).then(
      ({ prepare }) => prepare?.(),
      () => {},
    ),
  );
}

/**
 * What a tab shows for this state. When its content is still on the way, a sentence holds the place. A newer choice takes
 * this sentence away, so a content that comes late never covers what the visitor chose since.
 * @param {Name} name
 * @param {Opened} opened
 * @param {State} state
 * @param {Show} show
 * @returns {Node[]}
 */
export function drawTab(name, opened, state, show) {
  const content = here.get(name);
  if (content) return content.draw(opened, state, show);
  const { words } = opened.data;
  const waiting = el("p", { class: "loading", role: "status" }, say(words, "frame.tab_loading"));
  const replace = (/** @type {() => Node[]} */ drawContent) => {
    const place = waiting.parentElement; // null: a newer choice took it away
    if (place) keepFocus(place, () => waiting.replaceWith(...drawContent()));
  };
  loadTab(name)
    .then(({ draw }) => replace(() => draw(opened, state, show)))
    .catch((problem) => {
      console.error(problem);
      replace(() => [drawFailure(words)]);
    });
  return [waiting];
}

/**
 * The words for the link to the other set of questions. The link is in the content, so the content is here after a click.
 * @param {Name} name
 * @param {Opened} opened
 * @param {State} state
 */
export function sayQuestions(name, opened, state) {
  return here.get(name)?.sayQuestions?.(opened, state) ?? "";
}

/**
 * The page loads again and not the file alone, because a browser can remember that a module failed. The address keeps the
 * view.
 * @param {Opened["data"]["words"]} words
 */
function drawFailure(words) {
  const again = el("button", { type: "button" }, say(words, "frame.tab_again"));
  again.addEventListener("click", () => location.reload());
  return el("div", { role: "alert" }, el("p", {}, say(words, "frame.tab_failed"), " ", again));
}
