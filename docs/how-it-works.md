# How it works

A customer asks a question. The AI asks priceblind to search the catalogue, and gets the products without their prices.
It writes an answer. priceblind checks each sentence, removes some, and adds the prices of your catalogue. [The picture
in the README](../README.md#how-it-works) shows one question, step by step.

This page says what is guaranteed, and what is not. The exact rules and their limits are in [How it works, in
detail](how-it-works-details.md). This page uses these names:

- **the filter**: the checks that read each sentence of the AI and remove some;
- **the safety check**: after the filter, the program asks the AI if the sentences left hold safety advice;
- **the back room**: the side of the demo page that shows what the AI gets and writes;
- **`info`, `contact`, `delivers_to`**: settings of `shop.toml`: your rules, how to reach you, where you deliver.

## What the AI gets, and what it never gets

| About | The AI gets | It never gets |
| --- | --- | --- |
| The products | the name, the category, the description, the stock and the other versions | the prices and the totals of the catalogue. The column of the safety texts (the same words in a description do reach it). The ids, the links and the images |
| What the program says of them | which one is the cheapest, the most expensive or within the budget; that a price is on request, a safety text exists, or there is no product page | the prices behind it |
| The shop | its name, its categories, and the text `info` as it is, also its amounts. The carriers and their days | the delivery costs and postcodes, `delivers_to` and `contact` |
| The customer | the questions, with their amounts, names and postal addresses. When the page gives its id, the product of the page, at each question | the e-mails and the phone, card and bank account numbers that the program recognises. The IP address |
| The answer | its earlier searches and their results. The earlier answers, with the lines that the program wrote in them, but without the sentence on the price and the cards. For the safety check: the last two questions and the sentences left | the sentences removed, and why. The price that the program adds |

Two limits of this table:

- The program hides the amounts of a description when it recognises them. It [does not recognise all of
  them](#what-is-certain-and-what-is-not).
- When the program gave a price in a sentence, it hides [this
  price](how-it-works-details.md#the-words-of-the-customer) in the next questions. It does not hide a price that the
  customer read on a card.

**What goes to the AI, what never does, and who keeps what, for how long?**

![Flows: what the browser, the server and the AI provider send to each other, and what each one keeps](diagrams/data-sent-and-kept.drawio.png)

The AI does not read the safety texts either (`consumer_notice`): it would shorten them, or answer in their place. It
only learns that the website shows one under the product, and nothing when there is none. The program puts the whole
text under each product of the answer, [as you wrote it](setup.md#warnings-and-safety-information), with its web
addresses: it is your text, word for word. A long one is folded, and a click opens it.

Your prices are public anyway: this is a design choice that keeps the check simple. The AI knows no price, so
any amount that it writes is invented or copied. [What it changes in the
answers](measurements.md#does-hiding-the-prices-change-anything).

The AI has five tools, all read-only:

| Tool | The AI chooses | The program does |
| --- | --- | --- |
| `search_products` | words, category, budget, order | searches, filters and sorts with the real prices |
| `get_product` | a product | gives the full description and the other sizes or colours |
| `add_up` | a list of products | writes the total under the answer, with what was added up |
| `get_delivery` | nothing | writes the carriers, their costs and their areas under the answer |
| `get_contact` | nothing | writes the line `contact` of your settings under the answer. Without this line, the AI does not get the tool |

When a price matters to the answer, the program gives its conclusion and not the figures: *"Cheapest of the
products compared, which may not be the whole shop: Old Port blend, beans 250 g"*, *"Each one, bought alone, is within
the customer's budget"*. It never says "the cheapest of its category": a search can leave a part of the category out.
It does not say how many products it compared either: the filter lets through each figure that the AI got.

The details are on another page:

- The program removes [amounts, page codes and addresses](how-it-works-details.md#the-texts-of-your-catalogue) from
  the texts of your catalogue.
- It removes [the characters that show nothing](how-it-works-details.md#characters-that-show-nothing): they could hide
  instructions.
- For a question on delivery, [the program shows the carriers
  itself](how-it-works-details.md#delivery-and-a-question-that-goes-on).
- When your page gives the id of its product, [the program looks it up](how-it-works-details.md#the-page-of-a-product)
  for the AI.
- [The search](how-it-works-details.md#searching-without-a-vector-database) uses no vector database.

## What is kept, where and how long

| Where | What | Until |
| --- | --- | --- |
| The tab of the customer, with no cookie | the conversation, with its prices | the customer erases it, closes the tab, or opens a page more than one hour after the last answer |
| The memory of the program | the conversation, without the numbers and the e-mails that the program hides. 500 conversations at most: the oldest one goes first | one hour after the last answer, or a restart |
| The [file `log`](setup.md#4-measure-what-it-brings), only if you set it | the time, the words of the searches, the products shown, and counts. Not the question itself, but the words of a search can repeat some of its words | you delete it |
| The [access log of the web server](setup.md#https-and-a-limit) | the IP address and the time, as you set it | as you set it |
| The provider of the AI | what the AI gets | its own terms say it |

[Legal reminders for the European Union](setup.md#legal-reminders-for-the-european-union) has the details.

## The program reads the answer before the customer does

Hiding prices is not enough: a model that knows no price sometimes makes one up. So each sentence is checked,
and removed if it contains:

| Removed | Unless |
| --- | --- |
| an amount of money, even the one the customer has just written | it repeats a sentence of your own text word for word, such as "Delivery is free from 60 €" |
| any other number in figures: warranty, weight, percentage. In words ("twelve kilos"), it gets through | it is in the catalogue or in your text, or the customer wrote it with the same unit ("15 km") |
| "yes...", when the customer asks "is it 99 €?": the program gives [the real price](how-it-works-details.md#the-price-beside-the-amount-of-a-question) | the program has just checked that amount as a budget. Less usual ways to agree ("Yeah") get through |
| a product reference | the product exists, and it is not the reference of another product than the one that the sentence names, see [how the program knows](how-it-works-details.md#which-product-a-sentence-is-about) |
| a web or e-mail address that the AI did not read from you, in its [usual forms](how-it-works-details.md#web-and-e-mail-addresses-in-an-answer). Other forms get through | it is the same whole address as one in `name`, `info`, `contact` or a carrier of your settings, or in the title of a product that the AI got or of another version of it |
| a discount, something free, even when the AI refuses it | it repeats a sentence of your own text word for word |
| a rule on delivery, returns or warranty, or a request for a postcode | it repeats a sentence of your own text word for word: the program shows your lines on the subject itself |
| "see below", when nothing is below | never. The program can show your lines on returns, delivery and warranty in its place, [see there](how-it-works-details.md#see-below-without-a-known-subject) |
| a sign that forces the direction of the text, or a Hangul filler (U+115F, U+1160, U+3164, U+FFA0), which some browsers show as a blank: the customer would read something else than the program | never |
| a price comparison | it is about the product that the program itself found to be the cheapest or the most expensive of those it compared. "The cheapest of the shop" about this product gets through: the card says how many products were compared, and which ones |
| "within your budget" | the program checked it with the real prices |

The program judges each sentence without the [characters that show
nothing](how-it-works-details.md#characters-that-show-nothing): one of them inside a word does not hide this word. The
customer reads the sentence as the AI wrote it, because some emoji are several signs joined by such a character.

If nothing is left, the customer reads "Here is what I found" above the products or the lines of your text. With
nothing to show, the customer reads "I found no answer in the catalogue". When your text has no line on the subject, the
program says it itself: "I have no information from the shop on this point", or "This assistant cannot give a
discount or a promo code".

The program also writes some lines itself:

- Under a product that is sold out, it says [which other versions are in
  stock](how-it-works-details.md#a-version-that-is-sold-out).
- When the assistant has no answer, it adds [your line
  `contact`](how-it-works-details.md#when-the-assistant-has-no-answer), in most cases.
- Its lines are in [the language of the question](how-it-works-details.md#the-language-of-the-answer), English or
  French.

### The AI gives no safety advice

Wrong advice on a danger can hurt, and so can a wrong limit: "at least 100 kg" for "at most 100 kg". The AI is told to
give none, but it can forget. So the program sends it the words that are left, with the question and the one before it,
and asks it to reply with one word: `SAFETY` or `OTHER`. Its rules ask for `SAFETY` in two cases:

- **The question asks** if something is safe, dangerous, allowed or forbidden for a person, or if a person, an animal or
  a load can use a product, by weight, age or size ("Which one for a dog of 30 kg?"). Then no answer of the AI is good,
  not even "See below.": the program answers alone.
- **The answer gives**, under any other question, advice on a danger, a limit of weight, age or size, right or wrong, or
  says that a product suits a person, an animal or a load ("It is light, so a child can use it.").

All the rest is `OTHER`: stock, returns, a lock that resists thieves better, "It weighs 2 kg.", "It exists in M and L.".

**The customer reads the sentences of the AI only after `OTHER`.** With `SAFETY`, any other reply, a reply that was
cut, an error or no time left, the program removes them all: a doubt counts as `SAFETY`. The product cards, the
prices, the safety texts and your own lines stay. The product that the customer named and the one of the page come
too, even if the AI spoke of another. The customer reads: "This assistant gives no safety advice and does not say if a
product suits a person." [The safety check in detail](how-it-works-details.md#the-safety-check-in-detail) gives the
sentences that the program then adds, and what the check reads.

**What it costs.** One more call for each answer that still holds words of the AI: about 1,000 tokens read and one word
written, or more by a model that thinks first. The customer waits for it. It uses the same model, and the time that the
rest of the answer left.

**What can still pass.** The check is a model too, often a small one, and it can be wrong. With Claude Haiku 5.5, [none
of 60 answers that must go passed](measurements.md#does-the-safety-check-remove-what-it-must). Another model can do
worse.

- It can reply `OTHER` to real advice or to a limit. The customer then reads it.
- It reads only the last two messages that got an answer. A weight or an age given earlier, or in a message that failed,
  is not seen.
- The AI still chooses the products shown: one that does not fit the person can appear.

It also removes good answers: 2 of 30 in the same trial. One remark on a child removes the whole answer, with its advice
on the use: a shop for children will lose many. "I am 1.75 m tall, which size?" should get the products, but no choice
of the AI, because a wrong size of helmet or harness hurts and the program cannot tell it from a T-shirt. A model that
never replies with the one word loses all its words: to see it, try your shop with `priceblind demo shop.toml`, where
the back room shows each check.

### What is certain and what is not

**Certain, because it does not depend on the AI**

- The figures of every price, total and delivery cost come from your catalogue file or your settings. The
  currency sign comes from your settings.
- The program never sends the AI the price columns of your catalogue, nor the column of the safety texts. The same
  words in a description do reach it.
- Under each product that has a safety text in your catalogue file, the customer can read it whole, whatever the
  question and the answer. In a CSV file, a comma or a line break without quotes can cut a text before the program
  reads it: [how to avoid it](setup.md#warnings-and-safety-information).
- The AI cannot change anything in your shop: it has no tool for that.

**Reliable but not perfect, because it depends on recognising how things are written**

- Amounts are recognised next to a currency (€, $, £, "euros", "bucks"...), in figures or in words, or after a
  word like "costs". Without either, some get through: "around two hundred these days", or "it goes for 250
  today" if the catalogue also says 250 g.
- Discounts, free things and price comparisons are recognised in English and French, for the usual wordings. "It
  comes with a gift", "a bigger investment" or "it won't break the bank" get through.
- The program does not always know what the amount of the customer is for. "Is it 10 € cheaper elsewhere?" and "Can I
  pay with a gift card of 50 €?" get the real price beside that amount too.
- A false "Yes." gets through when the customer asks "Is the drill still 10?" without a currency, and the AI has just
  read a product with this number, such as "Box of 10 bits": this 10 can be a size. The cards show the real prices.
- An amount written in a name or a description without a currency ("Launch offer 149 instead of 199") is seen by the AI.
  The program hides the price of the product itself there only with its two decimals ("1300.55").
  With a currency, an amount written in an unusual way can still reach the AI.
- Rules on delivery, returns and warranty are recognised by their usual words. After "Do you deliver to Corsica?", a
  false "We cover Corsica as well." gets through, with the carriers below. It gets through with no carrier below on a
  first question in other words ("Do you cover Corsica?"), after a thank-you in the same message ("Thanks, I live in
  Corsica."), and when the question names a product ("And the Steel Mill, to Corsica?").
- In other languages than English and French, most promises and comparisons get through. An amount next to a
  currency sign is still removed.
- A letter of another alphabet that looks like one of ours, such as a Cyrillic "а" for an "a", hides its word from the
  program.
- Some honest sentences are removed by mistake.

**Not checked**

- The subject of an answer. The AI is told to answer on your shop, its products and their use ("How do I prune a rose?"
  in a garden shop), and to say what it can help with on anything else. This is an instruction to the model, not a check
  of the program: a person who insists can still get a poem. `max_questions_per_day` and a limit of spending at your
  provider bound what this costs you.
- A wrong statement without a figure ("this one is quieter"). The AI is told to take the facts of a product, such as its
  size or its material, from your catalogue only, and to say that it does not know the others.
- Advice on use. The AI is allowed to explain how to use a product with general know-how that your catalogue does not
  give, and this advice can be wrong.
- What a description says of your shop: opening hours, orders, a code, a site. The AI is told to take this from your
  settings only, and not to repeat it from a description, a name or a category. It can still believe a supplier.
- A limit of a product: the weight, the size or the age that a person, an animal or a load must have to use it. The AI
  is told to repeat none, to say neither yes nor no to "Can my son use it?", and to send the customer to the page of the
  product, or to your shop when your file gives no web address in `link`. It can forget, and a limit that it turns round
  ("at least" for "at most") is wrong. The [safety check](#the-ai-gives-no-safety-advice) then asks a model to find it,
  and can miss it.

  The four points above are instructions to the model too, not checks of the program: the safety check is a model as
  well. No test with a real model has measured yet how well the AI follows them. Only the safety check [was asked for
  real](measurements.md#does-the-safety-check-remove-what-it-must).
- Whether a safety remark or a limit is true. The [safety check](#the-ai-gives-no-safety-advice) asks a model to find
  them, and removes them. One that it misses can be false, above a right safety text.

## When something goes wrong

priceblind makes its checks in this order:

1. **The limits:** the size of the request, the questions of the day, one question at a time, the length of the
   conversation. The box takes 500 characters for a question.
2. **The search:** the program looks up the product of the page and those that the question names. Then the AI can ask
   for its tools.
3. **The filter:** the program reads each sentence of the AI, and removes some.
4. **The safety check:** the program asks the AI about the sentences left. When none is left, it does not ask.
5. **The price:** the program adds the lines of your shop, and the prices of the catalogue.

The words between quotes are those of a shop in English. "Then `contact`" means your line `contact`, if you wrote one.

| Problem | What the customer sees |
| --- | --- |
| A request is over 10,000 bytes, too slow to arrive (30 seconds) or not valid | "The assistant is not available right now.", then `contact` |
| Someone asks thousands of questions | "The assistant is not available right now.", then `contact`, after `max_questions_per_day` (1,000 until you change it), for everybody until the next day |
| A question comes before the end of the last answer in the same conversation | "I am still answering your last question. Ask again in a moment." |
| One customer asks more than 30 questions in the same conversation, or a very long one | "The assistant is not available right now.", then `contact`, once. Then a new conversation that remembers nothing |
| The page gives an id that is not in the catalogue | the same answers as on a page without an id |
| The model does not answer, or not in time: 90 seconds for the whole question, until you change `timeout` | "The assistant is not available right now.", then `contact` |
| The AI asks for tools six times, and so writes no answer | the same as when no words are left: the next two lines |
| No words of the AI are left, but there are products or lines of the shop to show | "Here is what I found." above them, or [a sentence of the program](#the-program-reads-the-answer-before-the-customer-does) on the subject or on the price |
| No words of the AI are left, and there is nothing to show | "I found no answer in the catalogue." or "I have no information from the shop on this point.", then `contact`. On a discount: "This assistant cannot give a discount or a promo code.", with `contact` only if the AI asked for it |
| The [safety check](#the-ai-gives-no-safety-advice) finds advice, gives no clear reply, fails or comes too late | "This assistant gives no safety advice and does not say if a product suits a person.", what to read or to do next, then the products, the lines of the shop and `contact`, without the words of the AI. When the check failed, the log gives the kind of error |
| A product has no price in the file | "Price on request" in place of the price |
| The export stopped working | when the shop sets `max_age_hours`, an older file hides the prices and the totals. The customer reads "See the price on the product page", with a link to this page when your file gives one. Without `max_age_hours`, the old prices stay |
| The new catalogue file is broken or missing | the previous catalogue |
| A few lines of the file are wrong | the other products, without the one just before a wrong line when its safety text may be cut; `check` lists the lines left out, and the log gives each cause with its count |
| A new file has fewer products than the previous one | the new file; the log gives both counts, because a shop can really remove products |
| A new file has fewer products with a safety text | the products, without the texts that are gone; the log gives both counts |
| A sale price is above the normal price, or has no normal price | the normal price, or "Price on request" when there is none |
| priceblind stops while a customer has the page open | "The assistant is not available right now.", then `contact`: the chat box got them with the page |
| priceblind is down when the page loads | your page without the chat box |

**A supplier can hide instructions in a description.** The program takes web and e-mail addresses out of the
descriptions and the categories that the AI reads, but [this has
limits](how-it-works-details.md#a-supplier-who-hides-instructions), and a false sentence can still pass.

The same checks in one diagram, with what the customer reads at each end:

<details>
<summary><b>Which checks does a question go through, in which order, and what does the customer read when one stops it?</b></summary>

![Activity: the limits, the search, the checks of each sentence, the safety check, then the price, with what the customer reads at each end](diagrams/question-activity.drawio.png)

</details>

## The code

The search, the checks and the prices use the Python standard library only; FastAPI and uvicorn serve the chat
box. In reading order, from the commands:

| File | Role |
| --- | --- |
| [`cli.py`](../priceblind/cli.py) | the commands: `demo`, `check`, `chat`, `serve`, `report` |
| [`catalog.py`](../priceblind/catalog.py) | reads the feed, searches |
| [`safety.py`](../priceblind/safety.py) | reads the safety texts |
| [`assistant.py`](../priceblind/assistant.py) | the conversation, the tools |
| [`guard.py`](../priceblind/guard.py) | checks the answers |
| [`visible.py`](../priceblind/visible.py) | removes the characters that show nothing |
| [`addresses.py`](../priceblind/addresses.py) | knows the form of a web or e-mail address, and compares two of them |
| [`clauses.py`](../priceblind/clauses.py) | knows where the next clause of a sentence starts, and the words that deny |
| [`names.py`](../priceblind/names.py) | compares the name of a product with a reference |
| [`advice.py`](../priceblind/advice.py) | asks the model if an answer is on a danger, a limit or whom a product suits |
| [`language.py`](../priceblind/language.py) | tells if a question is in English or in French |
| [`barcode.py`](../priceblind/barcode.py) | knows the form of a barcode, and finds those of your catalogue in a text |
| [`shop.py`](../priceblind/shop.py) | settings, and everything the program writes itself |
| [`llm.py`](../priceblind/llm.py) | the only file that talks to a model |
| [`server.py`](../priceblind/server.py), [`web/`](../priceblind/web) | the chat box and the demo page |
| [`demo/`](../priceblind/demo) | the demo shop and its recorded answers |
| [`recipes/`](../priceblind/recipes) | the SQL files that export the catalogue of PrestaShop or WooCommerce |
