// The chat box. On your shop page:
//   <div id="priceblind"></div>
//   <script async src="https://YOUR-ASSISTANT/chat.js"></script>
// On the page of a product, add its id: <div id="priceblind" data-product="42"></div>. "Is this one quiet?" then works.
// Keep "async": without it, the rest of your page waits for the assistant, even when the assistant is stuck.
// The box uses the font of your page. To match your shop, set --priceblind-ink (the text), --priceblind-paper (the
// background) or --priceblind-font on #priceblind. Take two solid colours (not "transparent": each is also written on
// the other) with a contrast of at least 4.5:1.
(() => {
  const server = new URL(".", document.currentScript.src);
  const MAX_KEPT = 50_000;  // characters of the conversation kept in the browser
  const SHORT = 200;  // characters of safety texts that a customer reads without a click: five lines on a phone
  const LONG_ID = 100;  // characters: a longer id names no product, so it is not sent
  // Milliseconds since the last answer: a price must not come back the next day. server.py has the same hour.
  const MAX_AGE = 60 * 60 * 1000;

  const style = `
    :host { display: grid; grid-template: minmax(0, 1fr) / minmax(0, 1fr); min-height: 384px; }
    /* The box grows with the conversation up to its max-height, or fills the height that the page gives to #priceblind. */
    .frame { display: grid; grid-template: minmax(0, 1fr) / minmax(0, 1fr); width: 100%; min-height: 100%; max-height: 100%; }
    * { box-sizing: border-box; }
    /* "all: initial" stops the page's styles from leaking in. No rem below: themes change the size of the root. */
    .box { all: initial; --ink: var(--priceblind-ink, #16213e); --paper: var(--priceblind-paper, #fff);
           /* For decoration only. No grey text: it would be the first to be unreadable with the colours of a shop. */
           --line: color-mix(in srgb, var(--ink) 18%, var(--paper));
           display: flex; flex-direction: column; height: 100%; min-height: 100%; max-height: min(40em, 80vh);
           background: var(--paper); color: var(--ink); font-size: 16px; line-height: 1.45;
           font-family: var(--priceblind-font, inherit); overflow-wrap: anywhere; }
    .talk { flex: 1; overflow-y: auto; padding: 1.25em; }
    .notice { margin: 0; font-size: .875em; }
    .messages { position: relative; container-type: inline-size; }
    /* As in a printed interview: the question in bold after the name. A receipt is torn off at the dashed line. */
    .customer { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: .75em; margin: 1em 0 .6em; padding-top: .8em;
                border-top: 2px dashed var(--ink); font-weight: 600; }
    .customer .name { font-weight: 400; }
    .answer { margin: 0 0 .9em; max-width: 60ch; white-space: pre-line; }
    .answer .name, .safety .name { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
    .product { display: grid; grid-template-columns: 4em minmax(5em, 1fr) auto; gap: .9em; align-items: center;
               padding: .7em 0; border-top: 1px solid var(--line); }
    .product img { width: 4em; height: 4em; object-fit: contain; }
    .product.no-image { grid-template-columns: minmax(5em, 1fr) auto; }
    .product a, .product b { color: inherit; font-weight: 600; }
    .product small { display: block; font-size: .875em; }
    .price { overflow-wrap: normal; padding: .3em .6em; background: #ffd500; color: #000; border-radius: 2px; text-align: right;
             font: 700 1.35em/1.1 "Barlow Condensed", "Avenir Next Condensed", "Roboto Condensed", "Arial Narrow", sans-serif; }
    .price.words { font-size: .95em; max-width: 8.5em; }
    /* A phone: next to each other, the name and the price would both break in the middle. */
    @container (max-width: 20.5em) {
      .product { grid-template-columns: 4em minmax(0, 1fr); row-gap: .4em; }
      .product.no-image { grid-template-columns: minmax(0, 1fr); }
      .product img { grid-row: span 2; }
      .price { grid-column: -2; justify-self: start; }
    }
    /* As on the label of a hazardous product: a frame, and its heading in a band. No red and no triangle: the shop, not
       this box, says how serious it is. */
    .safety { margin: 0 0 .9em; border: 2px solid var(--ink); font-size: .875em; }
    .safety summary { padding: .3em .7em; background: var(--ink); color: var(--paper); font-weight: 600;
                      text-decoration: underline; cursor: pointer; }
    .talk .safety summary:focus-visible { outline-offset: -4px; }  /* inside the band: outside, it has the colour of the paper */
    .safety[open] .read, .safety:not([open]) .hide { display: none; }
    .safety b { display: block; margin: .6em .7em 0; font-weight: 600; }
    .safety p { max-width: 60ch; margin: .6em .7em; white-space: pre-line; unicode-bidi: plaintext; }
    .safety b + p { margin-top: 0; }
    .note { font-size: .875em; font-weight: 600; margin: .4em 0 .1em; }
    .total { margin: 0; padding: .7em 0; border-top: 2px solid var(--ink); font-weight: 700; text-align: right; }
    .info, .delivery { margin: .3em 0 0; padding: .6em 0 0; border-top: 1px solid var(--line); list-style: none; font-size: .95em; }
    .info li, .delivery li { padding: .15em 0; }
    .delivery li { display: flex; justify-content: space-between; gap: 1em; }
    .delivery b { white-space: nowrap; }
    .erase { margin-top: .75em; padding: .3em 0; border: 0; background: none; color: inherit; font: inherit;
             font-size: .875em; text-decoration: underline; cursor: pointer; }
    /* Lines of the same paper as the answers, underlined like all that can be clicked in the box. */
    .suggestions { flex: none; max-height: min(17em, 35%); overflow-y: auto; border-top: 2px solid var(--ink); }
    .suggestions button { display: block; width: 100%; font: inherit; font-size: .875em; text-align: left; color: inherit;
                          padding: .45em calc(1.25em / .875); border: 0; background: none; text-decoration: underline;
                          cursor: pointer; }
    .suggestions button + button { border-top: 1px solid var(--ink); }
    .suggestions button:hover { text-decoration-thickness: 2px; }
    form { display: flex; border-top: 2px solid var(--ink); }
    input { flex: 1; min-width: 0; font: inherit; padding: .9em .5em .9em 1.25em; border: 0; color: inherit; background: none;
            text-overflow: ellipsis; }
    input::placeholder { color: inherit; opacity: 1; font-style: italic; }
    form button { font: inherit; font-weight: 600; padding: 0 1.25em; border: 0; background: var(--ink); color: var(--paper);
                  cursor: pointer; }
    :focus-visible { outline: 3px solid currentColor; outline-offset: -3px; }
    .talk :focus-visible { outline-offset: 2px; }
    button[aria-disabled] { opacity: .5; cursor: default; }`;

  function make(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text) element.textContent = text;  // never innerHTML: names and answers are not trusted
    return element;
  }

  // The names that the program quotes in a sentence: “Mug”, « Tasse ».
  const quoted = (text) => text.match(/“[^”]*”|«\u00a0.*?\u00a0»/g) ?? [];

  // For a screen reader, an answer in another language than the shop says it, part by part. Gives the function that writes
  // a text of the program in an element. `own`: the words of the merchant in this text, in order. They keep the language
  // of the shop, which is the one of the box. `set` corrects the signs of a text.
  const writer = (language, ofShop) => (element, text, own = [], set = (part) => part) => {
    if (language === ofShop) {
      element.append(set(text, ofShop));
      return element;
    }
    element.lang = language;
    let rest = text;
    for (const words of own) {
      const start = words ? rest.indexOf(words) : -1;
      if (start < 0) continue;
      const span = make("span", "", set(words, ofShop));
      span.lang = ofShop;
      element.append(set(rest.slice(0, start), language), span);
      rest = rest.slice(start + words.length);
    }
    element.append(set(rest, language));
    return element;
  };

  const isWeb = (address) => /^(https?:)?\/\//.test(address);

  function productRow(product, write) {
    const row = make("div", "product");
    if (product.image) {
      const image = make("img");
      image.src = isWeb(product.image) ? product.image : server + product.image;
      image.alt = "";
      row.append(image);
    } else {
      row.classList.add("no-image");
    }
    const middle = make("div");
    const name = make(isWeb(product.link) ? "a" : "b", "", product.title);
    if (name.tagName === "A") name.href = product.link;
    middle.append(name, write(make("small"), product.availability));
    // An answer kept by an older version has no list of the products compared.
    for (const line of [product.versions_in_stock, product.compared_with]) {
      if (line) middle.append(write(make("small"), line, quoted(line)));
    }
    const price = make("div", /\d/.test(product.price) ? "price" : "price words");
    row.append(middle, write(price, product.price));
    return row;
  }

  // The words of the merchant, never cut and never corrected. The line above them says that there is a warning, and what
  // a click does, also when they are folded.
  function safetyBox(product, headings, write) {
    const texts = product.safety_texts;
    const box = make("details", "safety");
    box.open = texts.reduce((length, { text }) => length + text.length, 0) <= SHORT;
    const kinds = texts.every(({ kind }) => kind) ? new Set(texts.map(({ kind }) => kind)) : [headings.safety];
    // The kinds that the merchant made up.
    const own = texts.map(({ kind }) => kind).filter((kind) => !Object.values(headings).includes(kind));
    const line = (action) => write(make("span", action), headings[action].replace("{kinds}", () => [...kinds].join(", ")), own);
    const summary = make("summary");
    summary.append(line("read"), line("hide"), make("span", "name", `, ${product.title}`));  // the name: for a screen reader
    box.append(summary);
    for (const { kind, text } of texts) {
      if (kind && texts.length > 1) box.append(write(make("b"), kind, own));
      const words = make("p", "", text);
      words.dir = "auto";  // a text in Arabic or Hebrew, in a shop in English
      box.append(words);
    }
    return box;
  }

  async function mount(host) {
    const settings = await (await fetch(new URL("settings", server))).json();
    if (host.shadowRoot) return;  // the script is twice on the page
    const { labels } = settings;
    const root = host.attachShadow({ mode: "open" });
    host.append(" ");  // never drawn, but a theme that hides its empty elements (div:empty) must not hide this one
    const box = make("section", "box");
    box.lang = settings.language;
    box.setAttribute("aria-label", labels.assistant);
    const talk = make("div", "talk");
    talk.tabIndex = -1;
    const messages = make("div", "messages");
    messages.setAttribute("aria-live", "polite");
    const erase = make("button", "erase", labels.erase);
    erase.hidden = true;
    const suggestions = make("div", "suggestions");
    const form = make("form");
    const input = make("input");
    const send = make("button", "", labels.send);
    input.placeholder = labels.ask;
    input.setAttribute("aria-label", labels.ask);
    input.maxLength = 500;
    form.append(input, send);
    talk.append(make("p", "notice", labels.notice), messages, erase);
    box.append(talk);
    if (settings.suggestions.length) box.append(suggestions);
    if (settings.free_text) box.append(form);
    if (root.adoptedStyleSheets) {  // also works on a site whose security policy (CSP) refuses <style>
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(style);
      root.adoptedStyleSheets = [sheet];
    } else {
      root.append(make("style", "", style));  // Safari before 16.4
    }
    const frame = make("div", "frame");
    frame.append(box);
    root.append(frame);

    let conversation = null;
    let kept = [];  // the questions and answers to draw again on the next page
    let answered = 0;  // when the last real answer came
    let written = null;  // what this page last read or wrote in the storage
    let asked;  // the last question on the screen
    let busy = false;  // not button.disabled: a disabled button loses the keyboard focus

    // One name for each assistant and shop: two shops can share the address of the page, and so its storage.
    const place = `priceblind ${server} ${settings.shop}`;

    function save() {
      let text;
      do text = JSON.stringify({ time: answered, conversation, kept });
      while (text.length > MAX_KEPT && kept.shift());
      try {
        sessionStorage.setItem(place, text);
        written = text;
      } catch {}  // blocked or full: the conversation lives on this page only
    }

    function forget() {
      conversation = written = null;
      kept = [];
      messages.replaceChildren();
      erase.hidden = true;
      try {
        sessionStorage.removeItem(place);
      } catch {}  // blocked: nothing was kept
    }

    function restore() {
      let text;
      try {
        text = sessionStorage.getItem(place);
      } catch {
        return;  // blocked
      }
      if (text === written) return;
      try {
        const saved = JSON.parse(text);
        if (!saved || Date.now() - saved.time > MAX_AGE) return forget();
        messages.replaceChildren();
        for (const { question, reply } of saved.kept) drawReply(drawQuestion(question), reply);
        ({ conversation, kept, time: answered } = saved);
        written = text;
        erase.hidden = false;
        scrollInside();
      } catch {
        forget();  // written by another version of this file
      }
    }

    // French wants a curly apostrophe (not in a web address), and no line break before these signs or inside a number.
    // The models type like on a keyboard.
    const typeset = (text, language) => language !== "fr" ? text
      : text.replace(/(?:https?:\/\/|www\.)\S+|(\p{L})'(?=[\p{L}\d])/gu, (all, letter) => letter ? `${letter}’` : all)
        .replace(/(\d) (?=\d{3}(?!\d))/g, "$1\u00a0").replace(/ ([:;!?»€%])/g, "\u00a0$1").replace(/« /g, "«\u00a0");

    // The name of the assistant is for screen readers only: the eye sees who speaks from the form of the message.
    function message(className, name, text, language = settings.language) {
      const element = make("p", className);
      const words = writer(language, settings.language)(make("span"), text, [], typeset);
      element.append(make("span", "name", name), " ", words);
      return element;
    }

    function drawQuestion(question) {
      asked = message("customer", labels.customer, question);
      const answer = message("answer waiting", `${labels.assistant}.`, labels.waiting);
      messages.append(asked, answer);
      return answer;
    }

    function drawReply(answer, reply) {
      // An answer kept by an older version, or the message of a failure, has no headings and no language.
      const { headings = labels, language = settings.language } = reply;
      const write = writer(language, settings.language);
      if (language !== settings.language) asked.lastChild.lang = language;
      answer.replaceWith(message("answer", `${labels.assistant}.`, reply.text, language));
      for (const product of reply.products) {
        if (product.note) messages.append(write(make("p", "note"), product.note));
        messages.append(productRow(product, write));
        // An answer kept by an older version has no safety text.
        if (product.safety_texts?.length) messages.append(safetyBox(product, headings, write));
      }
      if (reply.total) messages.append(make("p", "total", reply.total));
      if (reply.delivery.length) {
        const list = make("ul", "delivery");
        for (const option of reply.delivery) {
          const line = make("li");
          const words = write(make("span"), `${option.carrier}, ${option.days}`, [option.name], typeset);
          line.append(words, make("b", "", option.cost));
          list.append(line);
        }
        messages.append(write(make("p", "note"), headings.delivery, [settings.delivers_to], typeset), list);
      }
      const lines = [...(reply.info ?? []), reply.contact].filter(Boolean);  // an answer kept by an older version has less
      if (lines.length) {  // the shop's own words, so under its name. Last: above the products, they push the prices off a phone
        const list = make("ul", "info");
        list.append(...lines.map((line) => make("li", "", typeset(line, settings.language))));
        messages.append(make("p", "note", settings.shop), list);
      }
    }

    // The last question at the top of the box or, when the prices would not fit below it, just above.
    function scrollInside() {
      const [view, question, all] = [talk, asked, messages].map((element) => element.getBoundingClientRect());
      const fits = all.bottom - question.top <= view.bottom - view.top;
      talk.scrollTop += (fits ? question.top : question.bottom) - view.top;
    }

    function show() {
      (host.offsetHeight > innerHeight ? asked : host).scrollIntoView({ block: "nearest" });
      scrollInside();
    }

    async function ask(question) {
      if (busy) return;
      busy = true;
      const buttons = [...root.querySelectorAll("button")];
      buttons.forEach((button) => button.setAttribute("aria-disabled", "true"));
      const answer = drawQuestion(question);
      show();
      let reply = {
        text: labels.error, products: [], total: "", delivery: [], info: [], contact: settings.contact,
        conversation,  // it goes on
      };
      try {
        const id = host.dataset.product;  // read at each question: a shop can change it without loading a new page
        const product = id?.length > LONG_ID ? undefined : id;
        const response = await fetch(new URL("ask", server), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          referrerPolicy: "strict-origin",  // the address of the site, never of the page
          body: JSON.stringify({ question, conversation, product }),
        });
        if (!response.ok) throw new Error(response.status);
        reply = await response.json();
      } catch {}  // the customer reads labels.error, and how to reach the shop
      conversation = settings.free_text ? reply.conversation : null;  // recorded questions are independent
      // A failure does not restart the hour of the older prices. Leaving the page during an answer is one too.
      if (reply.text !== labels.error) {
        kept.push({ question, reply: { ...reply, back_room: undefined } });  // only what the customer saw
        answered = Date.now();
      }
      if (kept.length) save();  // also after a failure: a full conversation is closed, and its number must not come back
      drawReply(answer, reply);
      erase.hidden = false;
      show();
      buttons.forEach((button) => button.removeAttribute("aria-disabled"));
      busy = false;
      host.dispatchEvent(new CustomEvent("priceblind-answer", { detail: reply }));
    }

    erase.onclick = () => {
      if (busy) return;
      forget();
      talk.focus();  // the button is gone: the keyboard must not start again at the top of the page
      host.dispatchEvent(new CustomEvent("priceblind-erase"));
    };
    for (const question of settings.suggestions) {
      const button = make("button", "", question);
      button.onclick = () => ask(question);
      suggestions.append(button);
    }
    form.onsubmit = (event) => {
      event.preventDefault();
      const question = input.value.trim();
      if (busy) return;  // keep what was typed
      input.value = "";
      if (question) ask(question);
    };

    restore();
    // Back can show this page as it was left: the conversation may have gone on, or been erased, on another one.
    addEventListener("pageshow", (event) => {
      if (event.persisted && !busy) restore();
    });
  }

  const start = () => document.querySelectorAll("#priceblind").forEach((host) => mount(host).catch((error) => {
    console.warn(`priceblind: no chat box. Check that ${server}settings answers, and that "site" is`
      + ` "${location.origin}" in the settings file of the assistant.`, error);
  }));
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
