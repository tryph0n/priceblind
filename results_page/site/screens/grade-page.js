/* The page to grade: one answer at a time, what each gesture draws again, and the way from one answer to the next. */

import { findMissing, NOTHING } from "../calc/grade.js";
import { findNextToGrade, isGraded, listWay, settleWay } from "../calc/way.js";
import { byId, el, focusTitle } from "../parts/dom.js";
import { makeSheet } from "../parts/sheet.js";
import { putAddress, readAddress } from "../state/grade-address.js";
import { followTabs, openNotebook } from "../state/notebook.js";
import { drawGrades, drawPass, drawTurns } from "./grade-form.js";
import { followKeys } from "./grade-keys.js";
import { drawKinds } from "./grade-kinds.js";
import { arrange, DESK, makeParts, WIDE } from "./grade-layout.js";
import { drawNotices, tellDone } from "./grade-notices.js";
import { drawLink, makeNumbers } from "./grade-numbers.js";
import { closePeek, drawPeek } from "./grade-peek.js";
import { drawPlace } from "./grade-place.js";
import { drawAsked, drawEnd, drawExpected, drawScreen } from "./grade-read.js";
import { drawRemarks, followRemarks } from "./grade-remarks.js";
import { FORM, MISSING, NOTICES, NUMBERS, writeAll, writeEnd, writeOpened, writeTitle } from "./grade-words.js";
import { drawWritten } from "./grade-written.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../calc/grade.js").Grade} Grade */

/** The address of the end, once every answer is graded. */
const END = "fin";
/** How long a new answer takes no touch, in ms: the second tap of a double tap would grade it before it is read. */
const DOUBLE_TAP = 500;
/** Where the person says what a grade needs: the id of the button to press, or of the part that has the choices. */
const PLACES = {
  answered: "answered-2",
  rules: "written",
  lost: "lost",
  mistake: "mistake-no",
  false_rule: "mistake-yes",
  kinds: "kinds",
  other_amount: "answered-1",
  program: "program",
};

/**
 * `answer`: the one on the screen, or null at the end. `done`: the one that the person just graded. `isOut`: the address
 * named an answer that is not in the set. `isNew`: nothing was graded when this answer opened.
 * @typedef {object} Page
 * @property {Answer[]} answers
 * @property {import("../state/notebook.js").Notebook} notebook
 * @property {Answer | null} answer
 * @property {Answer | null} done
 * @property {boolean} isOut
 * @property {boolean} isNew
 * @property {boolean} isCorrection its grade was whole when it opened
 * @property {import("./grade-layout.js").Parts} parts
 * @property {ReturnType<typeof makeNumbers>} numbers the list of them
 * @property {HTMLDialogElement} sheet where the list is while the window has no room for it
 * @property {import("../calc/way.js").Way} way what the person chose for the arrows. It ends with the visit: in a week, they
 *   would not know why some answers are passed over.
 * @property {HTMLElement} main
 * @property {HTMLElement} heard
 */

/**
 * @param {import("../data/to-grade.js").ToGrade} data
 * @param {HTMLElement} main
 * @param {HTMLElement} heard where a screen reader is told what changed
 */
export function openPage(data, main, heard) {
  const { answers } = data;
  const notebook = openNotebook(data);
  const sheet = makeSheet(writeAll(answers.length), NUMBERS.close);
  const go = (/** @type {Answer} */ answer) => {
    move(page, answer);
    ignoreDoubleTap(main); // its second tap would be on what the sheet covered
  };
  const numbers = makeNumbers(answers, go, (way) => {
    page.way = way;
    update(page);
  });
  /** @type {Page} */
  const page = {
    answers,
    notebook,
    answer: null,
    done: null,
    isOut: false,
    isNew: true,
    isCorrection: false,
    parts: makeParts(),
    numbers,
    sheet,
    way: "all",
    main,
    heard,
  };
  history.scrollRestoration = "manual";
  follow(page);
  main.after(sheet);
  sheet.addEventListener("close", () => {
    // The browser gives the focus back to the button that opened the sheet, which may have been drawn again since.
    if (document.activeElement === document.body) document.getElementById("where")?.focus();
  });
  const index = el("div", { class: "index" }, numbers.node, followKeys(main, heard));
  const place = () => arrange(main, page.parts, index, sheet);
  place();
  open(page);
  for (const width of [WIDE, DESK]) {
    width.addEventListener("change", () => {
      place();
      drawForm(page);
    });
  }
  addEventListener("hashchange", () => {
    page.done = null;
    follow(page);
    show(page);
  });
  followTabs(() => {
    notebook.read();
    update(page);
  });
}

/**
 * Take the answer that the address names, else that of the last visit, else the first one to grade.
 * @param {Page} page
 */
function follow(page) {
  const { answers, notebook } = page;
  const [named, next] = [readAddress(), findNextToGrade(answers, notebook.grades, 0)];
  const place = named || notebook.readPlace();
  const found = answers.find(({ number }) => String(number) === place);
  const isEnd = place === END && next === null;
  page.answer = isEnd ? null : (found ?? next ?? answers[0]);
  page.isOut = named !== "" && named !== END && !found;
  putAddress(nameIt(page), { isStep: false });
}

/** @param {Page} page */
function nameIt({ answer }) {
  return answer ? String(answer.number) : END;
}

/**
 * Go to an answer, or to the end, as one step of Back.
 * @param {Page} page
 * @param {Answer | null} answer
 * @param {Answer | null} [done]
 */
function move(page, answer, done = null) {
  Object.assign(page, { answer, done, isOut: false });
  putAddress(nameIt(page));
  show(page);
}

/** @param {Page} page */
function show(page) {
  const { main, parts, heard, done, answer, answers, notebook } = page;
  page.sheet.close(); // Back can lead here too
  open(page);
  // The next answer begins where this one did, under the bar, and a header that is out of the window stays out.
  scrollTo(0, Math.min(scrollY, main.offsetTop));
  focusTitle(parts.asked);
  const before = done ? [tellDone(done, notebook.grades[done.number])] : [];
  const now = answer ? writeOpened(answer.number, answers.length) : writeEnd(answers.length);
  const unkept = notebook.isRefused() ? [`${NOTICES.unkept}.`] : [];
  heard.textContent = [...before, now, ...unkept].join(" ");
}

/**
 * Draw a new answer.
 * @param {Page} page
 */
function open(page) {
  const { answer, answers, notebook, parts } = page;
  page.isNew = Object.keys(notebook.grades).length === 0;
  page.isCorrection = answer !== null && isGraded(answer, notebook.grades);
  notebook.keepPlace(nameIt(page));
  document.title = writeTitle(answer?.number ?? null, answers.length);
  const key = answer ? [drawExpected(answer)] : [];
  parts.key.replaceChildren(...key);
  parts.peek.replaceChildren(...(answer ? [drawPeek(answer.key, parts.key)] : []));
  parts.asked.replaceChildren(answer ? drawAsked(answer) : drawEnd(answers.length, drawMarked(page)));
  parts.remarks.replaceChildren(...(answer ? [drawRemarks(readGrade(page), makeGestures(page))] : []));
  update(page);
}

/**
 * Draw what a gesture changes. The control that has the focus is made again: the new one gets it, by its id.
 * @param {Page} page
 */
function update(page) {
  const { answer, answers, notebook, parts } = page;
  const held = document.activeElement?.id;
  const number = answer?.number ?? null;
  const way = settleWay(answers, notebook.grades, page.way);
  parts.where.replaceChildren(...drawPlace(answers, number, notebook, way, () => page.sheet.showModal()));
  page.numbers.follow(number, notebook, way);
  parts.notices.replaceChildren(...drawNotices(notebook, page, (one) => move(page, one)));
  const [grade, gestures] = [readGrade(page), makeGestures(page)];
  parts.screen.replaceChildren(...(answer ? [drawScreen(answer, grade, gestures)] : []));
  parts.written.replaceChildren(...(answer ? drawWritten(answer, grade, gestures) : []));
  parts.kinds.replaceChildren(...(answer ? drawKinds(answer, grade, gestures) : []));
  if (answer) followRemarks(grade);
  drawForm(page);
  if (held) document.getElementById(held)?.focus({ preventScroll: true });
}

/** @param {Page} page */
function drawMarked(page) {
  const { answers, notebook } = page;
  return listWay(answers, notebook.grades, "marked").map((one) =>
    drawLink(one, notebook.grades, (answer) => move(page, answer)),
  );
}

/** @param {Page} page */
function drawForm(page) {
  const { answer, answers, notebook, parts } = page;
  const [grade, gestures] = [readGrade(page), makeGestures(page)];
  const way = settleWay(answers, notebook.grades, page.way);
  const turns = listWay(answers, notebook.grades, way);
  const [before, after] = drawTurns(turns, way, answer?.number ?? Infinity, gestures);
  if (!answer) {
    parts.pass.replaceChildren();
    parts.form.replaceChildren(el("div", { class: "keys" }, before, after));
    return;
  }
  const isLastOne =
    findNextToGrade(answers, { ...notebook.grades, [answer.number]: NOTHING }, answer.number) === answer;
  parts.pass.replaceChildren(...drawPass(answer, grade, isLastOne, gestures));
  const six = drawGrades(grade, gestures);
  parts.form.replaceChildren(
    ...(WIDE.matches
      ? [el("h2", {}, FORM.title), el("div", { class: "keys" }, six, before, after)]
      : [el("div", { class: "keys" }, before, six, after)]),
  );
}

/**
 * For a finger and a mouse only: the keyboard is already on the question, away from the button that it pressed.
 * @param {HTMLElement} main
 */
function ignoreDoubleTap(main) {
  const keepFocus = (/** @type {Event} */ event) => event.preventDefault();
  main.classList.add("is-just-open");
  main.addEventListener("mousedown", keepFocus);
  setTimeout(() => {
    main.classList.remove("is-just-open");
    main.removeEventListener("mousedown", keepFocus);
  }, DOUBLE_TAP);
}

/** @param {Page} page */
function readGrade({ answer, notebook }) {
  return (answer && notebook.grades[answer.number]) ?? NOTHING;
}

/**
 * @param {Page} page
 * @returns {import("./grade-form.js").Gestures}
 */
function makeGestures(page) {
  const pass = () => {
    move(page, findNextToGrade(page.answers, page.notebook.grades, page.answer?.number ?? 0), page.answer);
    ignoreDoubleTap(page.main);
  };
  const change = (/** @type {Grade} */ grade, isLast = false) => {
    const { answer, notebook, heard } = page;
    if (!answer) return;
    const wasRefused = notebook.isRefused();
    notebook.keepGrade(answer, grade);
    const missing = findMissing(answer, grade);
    if (isLast && missing === null && !page.isCorrection) {
      pass();
      return;
    }
    update(page);
    const isSaid = missing !== null && document.getElementById("pass") !== null;
    const said = !wasRefused && notebook.isRefused() ? NOTICES.refused : isSaid ? MISSING[missing] : "";
    if (heard.textContent !== said) heard.textContent = said; // not again at each letter of a remark
  };
  return {
    pass,
    open: (answer) => move(page, answer),
    change,
    note: (said) => change({ ...readGrade(page), ...said }),
    help(missing) {
      closePeek(page.parts.peek);
      const place = byId(PLACES[missing]);
      const isButton = place instanceof HTMLButtonElement;
      place.scrollIntoView({ block: isButton ? "nearest" : "start" });
      const first = isButton ? place : place.querySelector("button, input:enabled");
      if (first instanceof HTMLElement) first.focus({ preventScroll: true });
    },
  };
}
