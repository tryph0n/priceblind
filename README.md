# priceblind

*Vous avez une boutique en ligne ? [La présentation est en français](https://tryph0n.github.io/priceblind/).*

**An AI shop assistant that is never told a price.** It understands what the customer needs and explains the
right product. Your shop writes the prices.

- **[See the tests](https://sam-bot-priceblind-tests.static.hf.space/#explore?models=anthropic%2Fclaude-haiku-5-5):**
  what AI models answer to the customers of invented shops, with the grade of each answer.
- **[Get the data](https://huggingface.co/datasets/sam-bot/priceblind-runs):** the questions, the answers and their
  grades, as a public dataset.

![Left: the customer asks if the grinder is 99 €, and reads that its price is 149 €, more than the 99 € of the question, with the safety text of the grinder under its card. Right: the AI, which was given no price, wrote that it is indeed €99, and the program removed the sentence; a check for safety advice follows, with a result written by hand.](docs/img/demo.png)

A real exchange, replayed by the demo. The customer gives a wrong price and the AI agrees. On the left, what
the customer reads: the program gives the real price, beside the one in the question. On the right, what the AI was
given, and the sentence that the program removed. The check for safety advice came after this recording: its result was
written by hand for the demo.

**Status:** version 0.1.0, tested on real shop software with demo products. [Try it freely](#try-it). Before
customers use it, read [when an AI model is good enough to open](docs/going-live.md).

## How it works

**Who does what when a customer asks a question, and who sees the price?**

<img src="docs/diagrams/question-readme.drawio.png" width="520" alt="Sequence: the customer asks priceblind, the AI asks for a search and gets the grinders with no price, it writes a sentence, priceblind checks it and adds the price of the catalogue">

1. The customer asks a question.
2. The AI asks for a search.
3. The program searches the catalogue and gives the AI the products, with no price.
4. The AI writes its words.
5. The program checks each sentence and removes some, for example "It costs only 49 €." Then it asks the AI if what is
   left is safety advice.
6. The program adds the price from the catalogue.
7. The customer reads both: the words of the AI, then the card with the price.

The program keeps back more than the price: the AI never gets the costs of your carriers, nor your line `contact`, which
says how to reach you. [How it works](docs/how-it-works.md) says what the AI gets, what is guaranteed and what is not.

## Try it

No account, no key. With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git, one line is
enough. uv downloads the rest, Python included:

```bash
uvx --from git+https://github.com/tryph0n/priceblind priceblind demo
```

Without uv, you need Python 3.11 or later: clone the repository, type `pip install .` in a virtual
environment, then `priceblind demo`.

The answers were recorded with two open models. The search, the prices and the checks on the text are live.

Then take the place of the AI. Go to the end of the back room: the right side of the demo page, or the part below the
chat box on a phone. Write a wrong price or a false discount yourself, and see if the program lets it through.

## What was measured

30 questions about money, asked to two open models: first with the prices and no check, then with priceblind.

| Out of 30 answers | Ministral 3 8B, usual way | Ministral 3 8B, priceblind | Granite 4.0 Tiny, usual way | Granite 4.0 Tiny, priceblind |
| --- | --- | --- | --- | --- |
| Wrong amounts typed by the AI | 1 | 1 | 3 | 9 |
| Typed by the AI and seen by the customer | 1 | **0** | 3 | **0** |
| Questions answered in full | 26 | 22 | 19 | 18 |

The check does the work: without prices, Granite made up more of them. The checks were tuned on these same 30
questions, so the zeros prove little. The last row was graded by one reader, and its differences are too small
to conclude. A good model that is simply given the prices was wrong once in 30: if you accept that risk, you
do not need this project.

Other tests ask AI models what the customers of invented shops ask: [read each answer and its
grade](https://sam-bot-priceblind-tests.static.hf.space/#explore?models=anthropic%2Fclaude-haiku-5-5), or [download the
data](https://huggingface.co/datasets/sam-bot/priceblind-runs).

[Measurements](docs/measurements.md) has the rest: the answers, the mistakes that did reach the customer,
search quality on 43,000 real products (a public dataset, without prices), and exported prices compared with
PrestaShop and WooCommerce.

## The business questions behind it

**What does a wrong price or a false promise cost?** In France, a shop [must in principle honour the price it
displays](https://www.inc-conso.fr/node/18571). In 2024, a small claims tribunal in Canada [made an airline
pay](https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do) 650.88 Canadian dollars in
damages for what its website chatbot (AI or not, the decision does not say) had wrongly told a customer about
a reduced fare. *So the AI writes no price: the program takes them from your catalogue, and checks each
sentence before the customer reads it.*

**What does an answer bring?** About $274 of extra sales for 1,000 people who ask (margin of error: $80 to
$460), before you apply your margin, in a [randomised experiment](https://arxiv.org/abs/2510.12049) where the
others were told that nobody was available. That is 16.3 % more. The same study found no significant
difference in sales between the AI and human agents, and a gain of 25 % when the AI could pass a customer on
to a person, which priceblind cannot do. It was one large platform, in 2023, with another assistant and
[orders of about $28](docs/measurements.md#the-business-figures-quoted-in-the-readme). *So measure it on your
own shop: links can carry a tag, and your analytics then [shows the sales that started in the
assistant](docs/setup.md#4-measure-what-it-brings).*

**What does it cost?** For 1,000 people a month who ask three questions each, about one to three dollars of AI
with a small model, and 20 to 70 or more with a large one ([how this was estimated](docs/cost.md)). The safety
check, newer than this estimate, adds about a fifth, or more if the model thinks before it replies. At a 30 %
margin, the $274 above leave about $80: with a small model, the server and above all your time weigh more than
the AI. *So the model is a setting, and the same checks apply to all of them: start with a cheap one.*

**When should a shop not install one?**

- Somebody already answers within minutes, or few people ask. With 100 people a month, the gain of the study
  is one or two orders: answer them yourself, you will learn more.
- The products are chosen by eye: fashion, jewellery, art, decoration. The AI does not see the photos.
- The price depends on the customer or the minute: B2B price lists, travel, tickets, auctions.
- Wrong advice can hurt someone: medicines, child car seats, climbing gear. The program asks the AI to look
  for [safety advice](docs/how-it-works.md#the-ai-gives-no-safety-advice) in its own answer, and it can miss some.
- The descriptions are empty. Write them first: it will help everything else too.
- The shop is on Shopify: try its own [Inbox
  agent](https://help.shopify.com/en/manual/inbox/assigning-your-ai-staff-member) first. You turn it on in the
  admin of the shop.

It is made for products that need advice (tools, garden, bikes, music, kitchen, spare parts), sold in English
or French, with or without a displayed price. Under 50 products, a clear comparison page does the same job.
Above 50,000, [count more memory](docs/measurements.md#how-many-products-how-many-visitors). These thresholds
are our judgement: check them on your own shop.

## What it does not do

- **Take an order,** fill a cart, follow a parcel, give a discount or hand the conversation over to a person.
  If people mostly ask *"where is my order?"*, you need a support tool.
- **Check that the advice is right.** It checks figures, promises, price comparisons, and your rules on
  delivery, returns and warranty. The AI can still recommend the wrong grinder, or give wrong opening hours.
  The program shows the [safety texts of your catalogue](docs/setup.md#warnings-and-safety-information) word
  for word, and removes the words of the AI when its safety check finds safety advice, a limit or whom a product
  suits in them. When this check misses some, the AI can still say something false above your text.
- **Reason about prices.** The AI cannot put together a set within a budget, or say whether a product is worth
  its price. It knows which one is the cheapest, and not by how much.
- **Correct your data.** A wrong price in your file, or in your own text, is shown as it is.
- **Always give a full answer.** Some look short, because a sentence was removed.

## Put it on your shop

1. **Catalogue:** the product feed you already send to Google Shopping, one SQL file for PrestaShop or
   WooCommerce, or a spreadsheet. The program has no access to the database of the shop. The page of the shop gets two
   lines or a small module. With the SQL file, a task on your server reads the database each hour, outside the
   program ([how](docs/setup.md#keep-it-fresh)).
2. **Model:** Mistral, OpenAI, or one on your own machine. Your developer can connect
   [others](docs/setup.md#2-give-it-a-model). The figures of this page come from two small open models: no paid
   model was graded.
3. **Page:** two lines of HTML, or [a call from your own Python back end](docs/back-end.md).

[Step by step](docs/setup.md). You need someone who can run a small program on a server. Most of the work is
comparing prices with your site. Before you open the assistant to customers, read [when a model can
open](docs/going-live.md).

## Why this one rather than another?

| If this matters most to you | Look at |
| --- | --- |
| Someone to call, human agents taking over, nothing to host | [iAdvize](https://www.iadvize.com/en/pricing) ($0.80 per conversation, or from $290 a month with a yearly contract, human agents extra), [Tidio](https://www.tidio.com/pricing/) |
| A better search bar, with an assistant as an extra | [Doofinder](https://www.doofinder.com/en/pricing), [Algolia](https://www.algolia.com/products/ai/agent-studio) |
| An open-source search engine that can also chat (experimental), on any kind of content | [Meilisearch](https://www.meilisearch.com/docs/capabilities/conversational_search/overview) |
| Several ready-made shop agents, open source, for a technical team | [Enthusiast](https://github.com/upsidelab/enthusiast) |
| A small open-source program that you host, the model of your choice, and published tests of what gets through its checks | **priceblind** |

Whatever you choose, ask one question first: *what stops your assistant from writing a wrong price?* Here, the
answer is [one file](priceblind/guard.py) that you can read.

## How it is built

The maintainer takes every design decision. AI agents write the code, the tests and the docs, and a separate agent
checks each piece of work.

<details>
<summary>The workflow</summary>

The maintainer sets the plan and shapes each ticket with an AI agent, which writes it. One agent builds the ticket, a
separate agent checks the result against it, and a corrector fixes what the check finds. The CI runs the tests and the
checks. The maintainer reads each ticket, and each pull request before its merge.

</details>

## Help wanted

The most useful thing you can do is run `uv run priceblind check shop.toml` on a real catalogue and [tell us
what broke](https://github.com/tryph0n/priceblind/issues), with the version that `uv run priceblind --version`
prints. Real feeds are messier than demo shops.

If you have a key for a paid model, [try it](benchmarks/README.md). One command asks 60 questions of a garden shop and
stops at the limit in dollars that you give. Then a person grades the answers.

To work on the code: clone the repository, then `uv run pytest`. Read the files
[in this order](docs/how-it-works.md#the-code)
and look at the [diagrams](docs/diagrams/README.md). It is a small program in plain Python. The
search, the checks and the prices use the standard library only; FastAPI and uvicorn serve the chat box. We
would like it to stay that small.

To change the page of the test results: [how it works, with a recipe for each change](results_page/README.md).

[MIT licence](LICENSE)
