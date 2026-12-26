# In the back room

What happens between a customer's question and the answer, what is guaranteed, and what is not.

![One question, step by step](img/one-question.svg)

## The AI gets everything except the price

For each product the AI receives the name, category, description, availability, and whether other sizes or
colours exist. When a price is missing it is told "on request", otherwise nothing. Amounts written inside
names and descriptions are blanked out: "Was 99 €" becomes "Was [price hidden]". For delivery it receives
carriers and days, not costs.

This is done to avoid mistakes, not to keep a secret: your prices are public anyway.

It has four tools, all read-only:

| Tool | The AI chooses | The program does |
| --- | --- | --- |
| `search_products` | words, category, budget, order | searches, filters and sorts with the real prices |
| `get_product` | a product | gives the full description and the other sizes or colours |
| `add_up` | a list of products | writes the total under the answer, with what was added up |
| `get_delivery` | a postcode | finds the carriers and writes their costs under the answer |

When a price matters to the answer, the program gives its conclusion and not the figures: *"Cheapest: Old Port
blend"*, *"All of them are within the customer's budget"*.

## The program reads the answer before the customer does

Hiding prices is not enough: a model that knows no price sometimes makes one up. So each sentence is checked,
and removed if it contains:

| Removed | Unless |
| --- | --- |
| an amount of money, even the one the customer has just written | it repeats a sentence of your own text, such as "free delivery from 60 €" (or "free shipping from 60 €") |
| any other number: warranty, weight, percentage | it is in the catalogue or in your text, or the customer wrote it with the same unit ("15 km"), or it is a postcode for which the AI used `get_delivery` |
| "yes...", when the customer asks "is it 99 €?" | never: it would confirm a wrong price |
| a product reference | the product exists |
| a web address | it is in your text or in the catalogue |
| a discount, a gift, something free | your text or the catalogue says the same thing in the same words, or the AI is refusing it |
| a price comparison | it is about the product that the program itself found to be the cheapest or the most expensive |
| "within your budget" | the program checked it with the real prices |

If nothing is left, the customer reads "Here is what I found" and sees the products.

### What is certain and what is not

**Certain, because it does not depend on the AI**

- The figures of every price, total and delivery cost come from your catalogue file or your settings. The
  currency sign comes from your settings.
- The program never sends the AI the price columns of your catalogue.
- The AI cannot change anything in your shop: it has no tool for that.

**Reliable but not perfect, because it depends on recognising how things are written**

- Amounts are recognised next to a currency (€, $, £, "euros", "bucks"...), in figures or in words, or after a
  word like "costs". Without either, some get through: "around two hundred these days", or "it goes for 250
  today" if the catalogue also says 250 g.
- Discounts, gifts and price comparisons are recognised in English and French, for the usual wordings. "A
  bigger investment" or "it won't break the bank" get through.
- An amount written in a description without a currency ("Launch offer 149 instead of 199") is seen by the AI.
- Some honest sentences are removed by mistake.

**Not checked**

- A wrong statement without a figure ("this one is quieter"). The AI is told to rely on the description, and
  it usually does.

## Searching without a vector database

The search is the full-text engine built into SQLite. On 43,000 real products and 480 real queries, it does as
well as a small embedding model, in about 30 milliseconds and without another service to run. Combining both
would do a little better: [figures](measurements.md#is-plain-search-good-enough).

Three problems mattered more than the engine:

- **"The cheapest grinder" is not a pack of grinder cleaning tablets.** When sorting by price, the program
  first keeps the category of the best match, and the label says what was compared: "Cheapest of 6: Grinders".
- **A small model picks a wrong category or searches in the wrong language.** If a filter leaves nothing, the
  program widens the search instead of answering "we do not have that".
- **When the customer names a product, the program looks it up itself** and gives it to the AI with the
  question. The answer is faster, and a small model cannot forget to search.

## When something goes wrong

| Problem | What the customer sees |
| --- | --- |
| The export stopped working | no price after `max_age_hours`, and a link to the product page |
| The new catalogue file is broken or missing | the previous catalogue |
| A few lines of the file are wrong | the other products; `check` lists the lines left out |
| The model does not answer | "The assistant is not available right now" |
| Someone asks thousands of questions | the same message, after `max_questions_per_day`, for everybody until the next day |
| A supplier hides instructions in a description | at worst a false sentence, or a discount code or web address copied from that description. The AI has no access to orders, customers or prices |

## The code

About 1,800 lines of Python. The search, the checks and the prices use the standard library only; FastAPI and
uvicorn serve the chat box. In reading order:

| File | Role |
| --- | --- |
| [`catalog.py`](../priceblind/catalog.py) | reads the feed, searches |
| [`assistant.py`](../priceblind/assistant.py) | the conversation, the tools |
| [`guard.py`](../priceblind/guard.py) | checks the answers |
| [`shop.py`](../priceblind/shop.py) | settings, and everything the program writes itself |
| [`llm.py`](../priceblind/llm.py) | the only file that talks to a model |
| [`server.py`](../priceblind/server.py), [`web/`](../priceblind/web) | the chat box and the demo page |
