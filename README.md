# priceblind

*Vous avez une boutique en ligne ? [La présentation est en français](https://tryph0n.github.io/priceblind/),
avec un [calculateur de coût](https://tryph0n.github.io/priceblind/calculateur.html).*

**An AI shop assistant that is never told a price.** It understands what the customer needs and explains the
right product. Your shop writes the prices.

![Left: the customer asks if the grinder is 99 €, and sees the real price, 149 €. Right: the AI, which was given no price, wrote that it is indeed €99, and the program removed the sentence.](docs/img/demo.png)

A real exchange, replayed by the demo. The customer gives a wrong price and the AI agrees. On the left, what
the customer reads. On the right, what the AI was given, and the sentence that never left the back room. [See
it run](#try-it) in 30 seconds.

## The idea

People leave a shop when nobody answers *"is this one quiet?"* or *"will it fit my machine?"*. An AI can
answer, day and night, from your product descriptions. It can also announce a price that does not exist, in
the same confident tone. And the shop answers for it: in 2024, a Canadian tribunal [made an airline
pay](https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do) for what the chatbot of its site
had wrongly told a customer about a reduced fare.

So the work is split in two:

![The customer sees prices. The program writes them. The AI gets everything but the price.](docs/img/who-sees-what.svg)

[Follow one question through the back room](docs/how-it-works.md), and see what is guaranteed and what is not.

## What it can change for your shop

**Sales, if nobody answers your customers today.** In a [randomised experiment on 44,614
shoppers](https://arxiv.org/abs/2510.12049) who had a question before buying, those answered by an AI spent
16.3 % more than those who were told that nobody was available. That is about 1.3 more buyers for every 100
people who ask, not 16.3 % more sales for the whole shop. It was one large platform, in 2023, with another
assistant: take it as a reason to test, not as a promise. If you already answer within minutes, expect less.

**A small bill.** For 1,000 people a month who ask three questions each, the AI costs about one to three
dollars with a small model, and 20 to 70 or more with a large one. Add a small server and your time. [How this
was estimated, model by model](docs/cost.md).

**A list of what people want and you do not sell.** `priceblind report` counts the searches that matched
nothing in your catalogue.

**A way to know if it works.** Links carry a tag, so your usual analytics tool shows the sales that started in
the assistant. [What you can measure, and what you cannot](docs/setup.md#4-measure-what-it-brings).

## Who is it for?

An online shop with 50 to 50,000 products, whose customers hesitate and ask before they buy, and where nobody
has time to answer them all.

![Four questions. Do customers ask which product to choose? Is the answer in your descriptions? Does everybody see the same price, or none? Do more than 100 people ask each month? Four times yes: try priceblind.](docs/img/is-it-for-you.svg)

### Which kind of shop

| Made for | Not made for |
| --- | --- |
| **Products that need advice:** tools, garden, bikes and sport, music, kitchen, lighting, pets, craft, spare parts | **Products chosen by eye:** fashion, jewellery, art, decoration. The AI does not see your photos |
| **Shops that sell on quote** and show no price: windows, kitchens, made to measure. The assistant says so | **Prices that depend on the customer or the minute:** B2B price lists, travel, tickets, auctions |
| **PrestaShop, WooCommerce**, or any shop that can export a product file | **Shopify:** try its own [Inbox agent](https://help.shopify.com/en/manual/inbox/assigning-your-ai-staff-member) first, it needs no code |
| **Customers who write in English or French** | **Weekly groceries:** people know what they want, a good search bar is enough |
| | **Products where wrong advice can hurt someone:** medicines, child car seats, climbing or safety gear. The program checks figures, not advice |

You also need someone who can run a small program on a server.

### How many products

| Your catalogue | |
| --- | --- |
| Under 50 | Probably not worth it. A clear comparison page does the same job |
| 50 to 50,000 | What it is made for. 43,000 real products: ready in 4 seconds, about 1 GB of memory |
| 50,000 to 200,000 | It works, on a bigger server: 5 GB of memory for 200,000, and some searches get slow (0.4 s) |
| More | Not made for this. 400,000 did not fit in the 8 GB of our test machine |

### How many customers

Your turnover does not matter much. What counts is how many people ask something before buying: start from the
e-mails, calls and messages you already get.

| People who ask, per month | Extra buyers, if it went as in the study | |
| --- | --- | --- |
| 30 | 0 or 1 | Answer them yourself, you will learn more |
| 100 | 1 or 2 | Only if you earn a lot on each order |
| 1,000 | 8 to 18 | From here on, it is worth trying |
| 10,000 | 80 to 180 | Even better. Have someone follow the results |

That is a good case, not an average: in the study, nobody else was answering, and an average order was only
about $28. Nobody knows whether the gain is the same for a €500 machine. Against it, count a small server and
above all your time: [work out your own figures](docs/cost.md).

**These are minimums, not limits.** The more people ask, the more it is worth. One person often asks several
questions, which changes the load, not the gain: 10,000 people asking three questions each make about 1,000
questions a day on average. The daily limit is 1,000 at the start, to protect your bill: raise it first. With
43,000 products, our small test machine (two CPU cores) handled about 8 questions per second, with an AI that
takes four seconds to answer. No real shop has used it yet, so these volumes come from our tests, not from
experience.

### What it does not do

- Take an order, fill a cart, follow a parcel or handle a refund. If people mostly ask *"where is my order?"*,
  you need a support tool.
- Give a discount or negotiate.
- Hand the conversation over to a person.
- Make up for empty descriptions. Write them first: it will help everything else too.

## Why this one rather than another?

| If this matters most to you | Look at |
| --- | --- |
| Someone to call, human agents taking over, nothing to host | [iAdvize](https://www.iadvize.com/en/pricing) ($0.80 per conversation, or from $290 a month with a yearly contract, human agents extra), [Tidio](https://www.tidio.com/pricing/) |
| A better search bar, with an assistant as an extra | [Doofinder](https://www.doofinder.com/en/pricing), [Algolia](https://www.algolia.com/products/ai/agent-studio) |
| An open-source search engine that can also chat (experimental), on any kind of content | [Meilisearch](https://www.meilisearch.com/docs/capabilities/conversational_search/overview) |
| Several ready-made shop agents, open source, for a technical team | [Enthusiast](https://github.com/upsidelab/enthusiast) |
| **No price written by the AI, the model of your choice, no subscription, no access to your database** | **priceblind** |

Whatever you choose, ask one question first: *what stops your assistant from writing a wrong price?* Here, the
answer is a [file of about 400 lines](priceblind/guard.py) that you can read.

## Try it

No account, no key. With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git, one line is
enough. uv downloads the rest, Python included:

```bash
uvx --from git+https://github.com/tryph0n/priceblind priceblind demo
```

Without uv, you need Python 3.11 or later: clone the repository, type `pip install .` in a virtual
environment, then `priceblind demo`.

The answers were recorded with two open models. The search, the checks and the prices are live.

## Good idea, bad idea

**Why it is a good idea**

- A wrong price costs the shop money, or an argument with a customer.
- The same checks apply to any model: a cheap one, a self-hosted one, or next year's.
- They catch other inventions too: in one test, a 58 mm accessory recommended for a 51 mm machine.
- Your shop exports a file. Nothing is installed in it, and the assistant has no access to your database.

**Why it might be a bad one**

- The AI cannot say whether a product is worth its price, nor put together a set within a budget. It knows
  which one is the cheapest, not by how much.
- With a good model, simply giving it the prices already works well. In our tests it was wrong once in 30
  answers, and it was better at price comparisons. If you accept that risk, you do not need this project.
- Some answers look short, because a sentence was removed.
- It protects figures, not opinions. The AI can still recommend the wrong grinder.
- It was tested on genuine shop software with demo products. No real shop uses it yet.

## What was measured

30 questions about money, asked to two open models: first with the prices and no check, then with priceblind.

| Out of 30 answers | Ministral 3 8B, usual way | Ministral 3 8B, priceblind | Granite 4.0 Tiny, usual way | Granite 4.0 Tiny, priceblind |
| --- | --- | --- | --- | --- |
| Wrong amounts written by the AI | 1 | 1 | 3 | 9 |
| ...and seen by the customer | 1 | **0** | 3 | **0** |

Without prices, Granite made them up in 9 answers. That is why hiding them is not enough, and why every
sentence is checked. The checks were improved on these same questions, and 30 is a small number: trust the
rules, which you can read, more than the two zeros.

[Measurements](docs/measurements.md) has the rest: all the answers, the mistakes that did reach the customer,
search quality on 43,000 real products, and exported prices compared with PrestaShop and WooCommerce.

## Put it on your shop

1. **Catalogue:** the product feed you already send to Google Shopping, one SQL file for PrestaShop or
   WooCommerce, or a spreadsheet.
2. **Model:** Mistral, OpenAI, Claude, or one on your own machine.
3. **Page:** two lines of HTML.

[Step by step](docs/setup.md). Most of the work is comparing prices with your site.

## Help wanted

The most useful thing you can do is run `uv run priceblind check shop.toml` on a real catalogue and [tell us
what broke](https://github.com/tryph0n/priceblind/issues). Real feeds are messier than demo shops.

If you have a key for a paid model, measure it: `uv run python -m benchmarks.mesurer` asks 66 questions, costs
a few cents for a small model, and updates the table of the calculator ([guide, in
French](benchmarks/LISEZMOI.md)).

To work on the code: clone the repository, then `uv run pytest`. It is about 1,800 lines of plain Python. The
search, the checks and the prices use the standard library only; FastAPI and uvicorn serve the chat box. We
would like it to stay that small.

[MIT licence](LICENSE)
