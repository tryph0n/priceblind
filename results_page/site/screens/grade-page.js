/* The page to grade: one answer at a time, what each gesture does, and the way from one answer to the next. */

import { findMissing } from "../calc/grade.js";
import { findNextToGrade, isGraded } from "../calc/way.js";
import { byId, el, focusTitle } from "../parts/dom.js";
import { makeSheet } from "../parts/sheet.js";
import { listFormer } from "../state/former.js";
import { putAddress, readAddress } from "../state/grade-address.js";
import { followTabs, openNotebook } from "../state/notebook.js";
import { drawAnswer, drawChange, drawForm, readGrade } from "./grade-draw.js";
import { MISSING } from "./grade-form-words.js";
import { makeFormer } from "./grade-former.js";
import { makeHelp } from "./grade-help.js";
import { followKeys } from "./grade-keys.js";
import { arrange, DESK, makeParts, WIDE } from "./grade-layout.js";
import { tellDone } from "./grade-notices.js";
import { makeNumbers } from "./grade-numbers.js";
import { closePeek } from "./grade-peek.js";
import { makeSend } from "./grade-send.js";
import { MINE, SEND } from "./grade-send-words.js";
import { NOTICES, NUMBERS, writeAll, writeEnd, writeOpened, writeTitle } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../calc/grade.js").Grade} Grade */
/** @typedef {import("./grade-draw.js").Page} Page */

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
    drawChange(page, makeGestures(page));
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
    send: makeSend(notebook.copies, { set: data.set, total: answers.length }, MINE),
    sendPlace: el("section", { class: "of-send", "aria-label": SEND.title }),
    former: makeFormer(listFormer(data.set)),
    help: makeHelp(),
    sheet,
    way: "all",
    main,
    heard,
  };
  history.scrollRestoration = "manual";
  follow(page);
  main.after(sheet, page.help.sheet);
  sheet.addEventListener("close", () => {
    // The browser gives the focus back to the button that opened the sheet, which may have been drawn again since.
    if (document.activeElement === document.body) document.getElementById("where")?.focus();
  });
  const index = el("div", { class: "index" }, numbers.node, page.sendPlace, followKeys(main, heard), page.former.place);
  const place = () => arrange(main, page.parts, index, sheet);
  place();
  open(page);
  for (const width of [WIDE, DESK]) {
    width.addEventListener("change", () => {
      place();
      drawForm(page, makeGestures(page));
    });
  }
  addEventListener("hashchange", () => {
    page.done = null;
    follow(page);
    show(page);
  });
  followTabs(() => {
    notebook.read();
    drawChange(page, makeGestures(page));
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
  page.help.sheet.close();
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
  const { answer, answers, notebook } = page;
  page.isNew = Object.keys(notebook.grades).length === 0;
  page.isCorrection = answer !== null && isGraded(answer, notebook.grades);
  notebook.keepPlace(nameIt(page));
  document.title = writeTitle(answer?.number ?? null, answers.length);
  drawAnswer(page, makeGestures(page));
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
    drawChange(page, makeGestures(page));
    const isSaid = missing !== null && document.getElementById("pass") !== null;
    const said = !wasRefused && notebook.isRefused() ? NOTICES.refused : isSaid ? MISSING[missing] : "";
    if (heard.textContent !== said) heard.textContent = said; // not again at each letter of a remark
  };
  return {
    pass,
    open: (answer) => move(page, answer),
    change,
    explain: page.help.open,
    copy() {
      if (!DESK.matches) page.sheet.showModal();
      page.send.copy();
    },
    note: (said) => change({ ...readGrade(page), ...said }),
    help(missing) {
      closePeek(page.parts.peek);
      const place = byId(PLACES[missing]);
      const isButton = place instanceof HTMLButtonElement;
      place.scrollIntoView({ block: isButton ? "nearest" : "start" });
      const first = isButton ? place : place.querySelector("button:not(.link), input:enabled");
      if (first instanceof HTMLElement) first.focus({ preventScroll: true });
    },
  };
}
