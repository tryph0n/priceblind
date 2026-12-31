/* The blue part of the column: the filters, which nobody has to use, with the number of questions of each value. On a
 * phone, they are behind one button.
 */

import { afterDrawing, byId, el } from "../parts/dom.js";
import { nameQuestions } from "../parts/question-set.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { countEachValue, countListed } from "../state/counts.js";
import { openPage } from "../state/state.js";
import { isChosen } from "../state/view.js";
import { buildFilter } from "./filter.js";
import { nameSide } from "./view-name.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("./filter.js").Group} Group */

/**
 * The filters of a tab. Those that pick some of the answers wait for the choice, because there is no answer before it.
 * @param {Opened} opened
 * @param {State["tab"]} tab
 * @param {import("./choices.js").Column} column
 * @returns {import("./choices.js").Part}
 */
export function buildFilters(opened, tab, { choose, announce }) {
  const { data } = opened;
  const { words } = data;
  const opening = { ...openPage(data), tab };
  /** @type {State} */
  let present = opening;
  let news = "";
  const pick = (/** @type {string} */ key, /** @type {string[]} */ values, /** @type {string} */ said) => {
    choose({ filters: { ...present.filters, [key]: values } }, () => "");
    news = said; // told with the number of questions, which comes after the drawing
  };
  const groups = data.filters.filter(({ tabs }) => tabs.includes(tab)).map((filter) => buildFilter(data, filter, pick));
  for (const { key, node } of groups) node.id = nameNode(key);
  const { nodes, more, showChosen, showTotal, clear } = buildPanel(data, groups);
  clear.addEventListener("click", () => {
    choose(opening, () => say(words, "choices.cleared"));
    nodes.title.focus(); // the button is gone
  });

  const ofLines = tab === "explore" ? groups.filter(({ key }) => data.split_by.some((way) => way.filter === key)) : [];
  const countGroups = countInTurn(opened, groups);
  // The numbers of a list are counted only when it is seen, and it is seen when a part opens or the window grows.
  // The numbers can change its size: written in the notice itself, this is an error of the page in WebKit.
  new ResizeObserver(() => requestAnimationFrame(() => countGroups(present))).observe(nodes.panel);
  const update = (/** @type {State} */ state) => {
    present = state;
    news = "";
    showChosen(state);
    clear.hidden = write(data, state) === write(data, opening);
    for (const group of ofLines) group.showMarks(state.split_by === group.key ? state.marks : {});
    const { model, round, against } = state;
    const side = against && model && round ? nameSide(data, { model, round }) : null;
    for (const group of groups) {
      group.node.hidden = group.picksAnswers && !isChosen(state);
      group.update(state.filters[group.key] ?? []);
      group.nameSide(side);
      group.nameRepeats?.(state.models);
    }
    if (groups.some(({ isMore, key }) => isMore && state.filters[key])) more.open = true;
    afterDrawing(() => {
      if (state !== present) return;
      const questions = nameQuestions(words, countListed(opened, state));
      showTotal(questions);
      if (news) announce(say(words, "choices.filtered", { change: news, questions }));
      countGroups(state);
    });
  };
  return { nodes: [nodes.part], update };
}

/**
 * Leads a visitor from a sentence of the page to a filter: opens the panel of a phone, and gives the focus to the first
 * value that has a question.
 * @param {string} key of the filter
 */
export function leadToFilter(key) {
  const node = byId(nameNode(key));
  if (!node.checkVisibility()) node.closest(".optional")?.querySelector("button")?.click();
  /** @type {HTMLInputElement | null} */ (node.querySelector("input:enabled"))?.focus();
}

/**
 * The id of a filter in the page, which shows the filters of one tab at a time.
 * @param {string} key
 */
function nameNode(key) {
  return `filter-${key}`;
}

/**
 * A function that counts the values of each group that is seen, one group at a time: a click between two of them does
 * not wait for the others.
 * @param {Opened} opened
 * @param {Group[]} groups
 */
function countInTurn(opened, groups) {
  /** @type {State} */
  let counting;
  /** @type {Set<Group>} */
  let counted = new Set();
  let isWaiting = false;
  const next = () => {
    isWaiting = false;
    const group = groups.find((one) => !counted.has(one) && one.node.checkVisibility());
    if (!group) return;
    counted.add(group);
    group.showNumbers(countEachValue(opened, counting, group.key));
    isWaiting = true;
    setTimeout(next);
  };
  return (/** @type {State} */ state) => {
    if (state !== counting) {
      counted = new Set();
      counting = state;
    }
    if (!isWaiting) next();
  };
}

/**
 * The elements round the groups: the title with the total, "Clear all", "More filters", and what a phone shows.
 * @param {Data} data
 * @param {Group[]} groups
 */
function buildPanel(data, groups) {
  const { words } = data;
  const title = el("h2", { tabindex: "-1" });
  const clear = el("button", { type: "button", class: "as-link" }, say(words, "choices.clear"));
  const more = buildMore(data, groups);
  const done = el("button", { type: "button", class: "done" });
  const shown = groups.filter(({ isMore }) => !isMore).map(({ node }) => node);
  const head = el("div", { class: "head" }, title, clear);
  const panel = el("div", { class: "panel", id: "filters" }, head, ...shown, more, done);

  const [summary, total] = [el("span", { class: "note" }), el("span", { class: "note" })];
  const button = el("button", { type: "button", class: "opener", "aria-controls": "filters" });
  button.append(el("b", {}, say(words, "choices.filters")), " ", summary, " ", total);
  const part = el("div", { class: "optional" }, button, panel);
  const open = (/** @type {boolean} */ isOpen) => {
    part.classList.toggle("is-open", isOpen);
    button.setAttribute("aria-expanded", String(isOpen));
  };
  button.addEventListener("click", () => open(!part.classList.contains("is-open")));
  done.addEventListener("click", () => {
    open(false);
    button.focus();
  });
  open(false);

  const showChosen = (/** @type {State} */ { filters }) => {
    const number = groups.flatMap(({ key }) => filters[key] ?? []).length; // another tab can have more filters
    summary.textContent = number === 0 ? say(words, "choices.none") : say(words, "choices.chosen", { number });
  };
  const showTotal = (/** @type {string} */ questions) => {
    title.textContent = questions;
    total.textContent = questions;
    done.textContent = say(words, "choices.show", { questions });
  };
  return { nodes: { part, panel, title }, more, showChosen, showTotal, clear };
}

/**
 * "More filters", closed, with the names of those that are in it.
 * @param {Data} data
 * @param {Group[]} groups
 */
function buildMore({ words }, groups) {
  const some = groups.filter(({ isMore }) => isMore);
  const names = some.map(({ label }) => label.toLowerCase()).join(", ");
  const summary = el("summary", {}, el("span", { class: "as-link" }, say(words, "choices.more")));
  summary.append(el("span", { class: "more-names" }, names.charAt(0).toUpperCase() + names.slice(1)));
  return /** @type {HTMLDetailsElement} */ (el("details", { class: "more" }, summary, ...some.map(({ node }) => node)));
}
