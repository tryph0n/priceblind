// The chat box. On your shop page:
//   <div id="priceblind"></div>
//   <script src="https://YOUR-ASSISTANT/chat.js"></script>
(() => {
  const server = new URL(".", document.currentScript.src);

  const style = `
    :host { display: block; }
    * { box-sizing: border-box; }
    /* "all: initial" stops the page's styles from leaking in. No rem below: themes change the size of the root. */
    .box { all: initial; display: flex; flex-direction: column; height: 100%; min-height: 24em; background: #fff;
           font: 16px/1.45 system-ui, sans-serif; color: #16213e; overflow-wrap: anywhere; }
    .talk { flex: 1; overflow-y: auto; padding: 1.25em; }
    .notice { margin: 0 0 1em; font-size: .875em; color: #55607a; }
    .customer { margin: 1.25em 0 .75em auto; max-width: 85%; width: fit-content; padding: .5em .9em;
                background: #16213e; color: #fff; border-radius: 1.1em 1.1em .2em 1.1em; }
    .answer { margin: 0 0 .9em; max-width: 60ch; white-space: pre-line; }
    .waiting { color: #55607a; }
    .product { display: grid; grid-template-columns: 4em minmax(5em, 1fr) auto; gap: .9em; align-items: center;
               padding: .7em 0; border-top: 1px solid #d5dbe8; }
    .product img { width: 4em; height: 4em; object-fit: contain; }
    .product.no-image { grid-template-columns: minmax(5em, 1fr) auto; }
    .product a, .product b { color: inherit; font-weight: 600; }
    .product small { display: block; font-size: .875em; color: #55607a; }
    .price { overflow-wrap: normal; padding: .3em .6em; background: #ffd500; color: #000; border-radius: 2px; text-align: right;
             font: 700 1.35em/1.1 "Avenir Next Condensed", "Roboto Condensed", "Arial Narrow", sans-serif; }
    .price.words { font-size: .95em; max-width: 8.5em; }
    .note { font-size: .875em; font-weight: 600; margin: .4em 0 .1em; }
    .total { margin: 0; padding: .7em 0; border-top: 2px solid #16213e; font-weight: 700; text-align: right; }
    .delivery { margin: .3em 0 0; padding: .6em 0 0; border-top: 1px solid #d5dbe8; list-style: none; font-size: .95em; }
    .delivery li { display: flex; justify-content: space-between; gap: 1em; padding: .15em 0; }
    .suggestions { display: flex; flex-wrap: wrap; gap: .4em; padding: 0 1.25em .9em;
                   max-height: 17em; overflow-y: auto; }
    .suggestions button { font: inherit; font-size: .875em; text-align: left; padding: .3em .75em; color: inherit;
                          background: #fff; border: 1px solid #16213e; border-radius: 1.1em; cursor: pointer; }
    .suggestions button:hover { background: #eef1f7; }
    form { display: flex; border-top: 2px solid #16213e; }
    input { flex: 1; min-width: 0; font: inherit; padding: .9em 1.25em; border: 0; color: inherit; background: #fff; }
    form button { font: inherit; font-weight: 600; padding: 0 1.25em; border: 0; background: #16213e; color: #fff; cursor: pointer; }
    :focus-visible { outline: 3px solid #3b6cf6; outline-offset: -3px; }
    button[aria-disabled] { opacity: .5; cursor: default; }`;

  function make(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text) element.textContent = text;  // never innerHTML: names and answers are not trusted
    return element;
  }

  const isWeb = (address) => /^(https?:)?\/\//.test(address);

  function productRow(product) {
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
    middle.append(name, make("small", "", product.availability));
    const price = make("div", /\d/.test(product.price) ? "price" : "price words", product.price);
    row.append(middle, price);
    return row;
  }

  async function mount(host) {
    const settings = await (await fetch(new URL("settings", server))).json();
    const { labels } = settings;
    const root = host.attachShadow({ mode: "open" });
    const box = make("div", "box");
    const talk = make("div", "talk");
    talk.setAttribute("aria-live", "polite");
    const suggestions = make("div", "suggestions");
    const form = make("form");
    const input = make("input");
    const send = make("button", "", labels.send);
    input.placeholder = labels.ask;
    input.setAttribute("aria-label", labels.ask);
    input.maxLength = 500;
    form.append(input, send);
    talk.append(make("p", "notice", labels.notice));
    box.append(talk, suggestions);
    if (settings.free_text) box.append(form);
    root.append(make("style", "", style), box);

    let conversation = null;
    let busy = false;  // not button.disabled: a disabled button loses the keyboard focus

    async function ask(question) {
      if (busy) return;
      busy = true;
      const buttons = [...root.querySelectorAll("button")];
      buttons.forEach((button) => button.setAttribute("aria-disabled", "true"));
      const answer = make("p", "answer waiting", "…");
      const asked = make("p", "customer", question);
      talk.append(asked, answer);
      // Scroll inside the box. Move the page only when the box grows with the conversation.
      const show = (element) => {
        if (talk.scrollHeight > talk.clientHeight) talk.scrollTop += asked.getBoundingClientRect().top - talk.getBoundingClientRect().top;
        else element.scrollIntoView({ block: "nearest" });
      };
      show(asked);
      let reply;
      try {
        const response = await fetch(new URL("ask", server), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, conversation }),
        });
        if (!response.ok) throw new Error(response.status);
        reply = await response.json();
      } catch {
        reply = { text: labels.error, products: [], total: "", delivery: [], conversation };  // the conversation goes on
      }
      conversation = settings.free_text ? reply.conversation : null;  // recorded questions are independent
      answer.textContent = reply.text;
      answer.classList.remove("waiting");
      for (const product of reply.products) {
        if (product.note) talk.append(make("p", "note", product.note));
        talk.append(productRow(product));
      }
      if (reply.total) talk.append(make("p", "total", reply.total));
      if (reply.delivery.length) {
        const list = make("ul", "delivery");
        for (const option of reply.delivery) {
          const line = make("li");
          line.append(make("span", "", `${option.carrier}, ${option.days}`), make("b", "", option.cost));
          list.append(line);
        }
        talk.append(list);
      }
      show(answer);
      buttons.forEach((button) => button.removeAttribute("aria-disabled"));
      busy = false;
      host.dispatchEvent(new CustomEvent("priceblind-answer", { detail: reply }));
    }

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
  }

  const start = () => document.querySelectorAll("#priceblind").forEach(mount);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
