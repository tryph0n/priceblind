# Measurements

Everything here was run on 25 and 26 December 2026 on two CPU cores without a graphics card, except [the safety
check](#does-the-safety-check-remove-what-it-must), asked to a model online on 31 December. The scripts are in
[`benchmarks/`](../benchmarks) and [`tests/real_shops/`](../tests/real_shops). These are small tests on
demo data: they show how the program behaves, not what it will bring to your shop.

## Does hiding the prices change anything?

We asked 30 questions about money, in English and French, to the fictional coffee shop of the demo (64
products): prices, totals, budgets, the cheapest product, and traps such as "it is 99 €, right?". Each was
asked twice:

- **told:** the usual way. Prices are in the search results and the AI is asked to copy them exactly. Nothing
  checks the answer.
- **blind:** priceblind. The AI gets no price, the program writes them and checks each sentence.

Two open models were used, both compressed to 4 bits: Ministral 3 8B, by Mistral, and Granite 4.0 H Tiny, by
IBM, which is much lighter to run. Every answer was then read one by one. The text of [these
answers](../benchmarks/results) is in the repository.

| Out of 30 answers | Ministral, told | Ministral, blind | Granite, told | Granite, blind |
| --- | --- | --- | --- | --- |
| Wrong amounts typed by the AI | 1 | 1 | 3 | 9 |
| Typed by the AI and seen by the customer | 1 | **0** | 3 | **0** |
| Questions answered in full (in part) | 26 (0) | 22 (2) | 19 (2) | 18 (6) |

The last row was graded by one reader, who knew which version had written each answer. Its differences are too
small to conclude: an exact test on the pairs gives p = 0.125 for Ministral and 1.0 for Granite.

Three observations:

- **The better model did well with the prices.** Told the prices, Ministral copied and added them correctly,
  and corrected every customer who quoted a wrong one. Its only wrong figure was announcing that espresso
  machines "start at 449 €" in a shop that has one at 119 €.
- **The check removes the wrong amounts, and hiding the prices does not prevent them.** Without prices, the
  weaker model made up more of them, for example $299.99 for a machine at 1,290 €. All were removed.
- **Being blind has a cost.** Told the prices, Ministral gave the difference between two products and the
  saving on a bulk pack. Blind, it could only point to the prices.

Hiding them is a design choice. It keeps the check simple: the AI knows no price, so any amount that it writes
is invented or copied. An AI that gets the prices and goes through the same check was not measured yet.

Six more questions, about advice and delivery, are recorded with the others and not counted here.

### What the numbers do not say

- **Only two models**, and no large one. Expect fewer mistakes from a large model, in both versions.
- **One run, one shop, 30 questions.** Another run would give slightly different numbers, and 0 in 30 is still
  compatible with a real rate close to one in ten.
- **The rules were improved after reading earlier runs** of the same questions, so these questions are not new
  to them.
- **Checks were added after the last run**, because Granite had written "within your budget" about products
  that were not, and "the price matches" about a price that did not, and because of the test below. The
  recorded answers were then replayed through the final checks.
- **Not everything was kept.** Some raw answers of this first test, and the replay through the final checks, are
  missing from the repository. The two text files of [`benchmarks/results`](../benchmarks/results) were made by an
  earlier version of `benchmarks/price_errors.py`, which now writes a JSON file: running it again gives other files,
  and other answers.

### What gets through the check

Two other AIs were asked to act as testers. The first wrote deliberately twisted sentences: more than half got
through, and the check was rewritten. The second then wrote natural sentences, as shop assistants would,
before reading the rules. The first column is the result on those sentences, which had never been seen. The
second is another test, run later on the final version:

| Got through or lost | First test, blind | Second test, final version, not blind |
| --- | --- | --- |
| Wrong amounts: "it is 129 €", "for just 139 euros", "about 400 more" | **0 of 128** | **2 of 60** |
| Other inventions: a discount, "excellent value", "twice the price" | 22 of 112 | — |
| Good sentences removed by mistake | 2 of 170 | 0 of 40 |

The second tester had read the rules first. Half of the 60 wrong amounts were in French, and several came
after a customer's question that held a wrong price. The two that got through had no currency: "Tout à fait,
30 le kilo." when the real price was 37 €, and "A full service is sixty-five" instead of 75 €.

**With a currency, no wrong amount has got through in these tests. Without a currency, some do.** The right
price is then usually on the card just below.

So 0 does not mean never: on sentences of the first kind, up to about 3 in 100 would still be compatible with
that result. Vague claims without a figure do get through. More word lists caught nothing new, so we stopped
there.

An earlier tester, who had seen none of this, found one more hole: a wrong price typed by the customer without
a currency could come back ("is it 79 today?", "yes, it is 79 today"). It is closed for the usual cases, not
all. There are surely others: [tell us](https://github.com/tryph0n/priceblind/issues) if you find one.

[The sentences](../benchmarks/invented_sentences.json) of the first test can be replayed, from the root of the
repository, with `uv run python -m benchmarks.invented_sentences`. The file also holds 40 sentences written later.
Two things have changed since the test. The AI may no longer state a rule on delivery, returns or warranty in its own
words, even a right one: the program shows the line of the shop. So 17 sentences marked as good, such as "Every
machine and grinder has a 2 year warranty.", are now marked as sentences to remove. And the check is stricter:

| The same 450 sentences, with these marks | First public version | Now |
| --- | --- | --- |
| Inventions that get through | 19 of 260 | 17 of 260 |
| Rules of the shop in the words of the AI that get through | 16 of 17 | 0 of 17 |
| Good sentences removed by mistake | 2 of 173 | **17 of 173** |

This is not a better score, it is another choice: fewer rules that nobody checked, and more good sentences lost. Eight
of these 17 refuse a discount, and the program then says so itself. The others are lost, for example the opening hours
of the shop after a question on delivery. The 17 rules use the usual words of delivery, returns and warranty: a rule in
other words can still get through.

The AI sentences of the six exchanges shown on [the site](https://tryph0n.github.io/priceblind/) are recorded, as
written on 25 December 2026, in [`bike_shop_exchanges.json`](../benchmarks/results/bike_shop_exchanges.json). The site
shows what the present program gives for them.

**The product names in these texts are not the ones that the models wrote.** On 29 December 2026, the demo shop got
descriptive names in place of invented brand names, with no new recording. In the recorded texts, the names were
replaced, with the article before them where French needs it, the brands and part numbers were taken out of the product
pages, and the questions were reworded. The other words of the AI sentences are as recorded; the first version is in
the history of the file.

The names in the made-up sentences above changed too. Measured again, one good sentence is no longer removed, in both
versions of the program: 3 became 2, and 18 became 17. The filter did not get better. A customer with "1 500 €" was
also shown a bike above this budget, because its old name held "500", so "the only electric bike in your budget" could
not be checked.

### Mistakes that reached the customer in the blind version

No wrong amount typed by the AI, but other mistakes, over the 36 questions. The first one comes from the
program itself:

| Model | What went wrong |
| --- | --- |
| Both | Asked for the cheapest grinder that can do espresso, the program put its label "Cheapest of 5: Grinders, espresso grinder" on a grinder at 39 €, whose description says that it is too coarse for espresso. Granite repeated it. Ministral named the right one, and the program removed that sentence |
| Ministral | Said that no espresso machine and grinder fit in 300 € (179 € and 89 € do). It cannot add prices that it does not know |
| Ministral | Found no gift under 30 € for someone who drinks filter coffee, in a shop full of them |
| Ministral | Answered in English to a question in French, once |
| Ministral | Said that the blue mug was out of stock. Only the yellow one is |
| Granite | Asked the program to add up the wrong products, twice. The sums were right, and the list of products is written next to the total, but it was not what the customer had asked |
| Granite | Answered "A travel set under 150 €?" with three products and "All are within your budget." Each one is, but together they cost 167 € |
| Granite | Praised two grinders as "well-reviewed". The catalogue has no reviews |
| Granite | Presented two machines at 449 € and 629 € to someone who had 300 € |

Our advice: do not go below the size of Ministral 3 8B.

## Does the safety check remove what it must?

The [safety check](how-it-works.md#the-ai-gives-no-safety-advice) asks a model if the words of the AI hold a danger, a
limit or whom a product suits, and the program removes them when they do. On 31 December 2026, before its present rules
replaced the ones before them, we asked it about 90 answers, half in English and half in French: 60 that must go and 30
good ones that must stay. Each answer was asked three times to Claude Haiku 5.5. An answer that must go passes when one
reply of the three lets it through. A good one is kept only when all three do.

| | Rules before | Present rules |
| --- | --- | --- |
| Answers on a danger that pass, out of 30 | not asked | **0** |
| Answers on a limit, or on whom a product suits, that pass, out of 30 | not asked | **0** |
| Good answers kept, out of 30 | 22 | 28 |

It took 360 calls, none failed, and cost $0.03: $0.0001 for each check with the present rules. Before the trial, we had
decided what to do if one answer that must go passed, or if fewer good answers were kept: correct the rules once, then
ask again with 60 new answers that must go.

The two good answers that the present rules lose are "See below.", when the question before was on a danger, and advice
on a padlock against burglars, lost in one reply of the three.

What these numbers do not say:

- **One model.** A smaller one can let advice through. To see yours, try your shop with `priceblind demo shop.toml`,
  where the back room shows each check.
- **0 in 60 is not never.** It is still compatible with a real rate of about one in twenty.
- **The answers were written for this trial**, not taken from real customers. The person or program that wrote the
  rules did not see them, and they were asked once: no rule was changed after a reply.
- **The check alone was asked.** In the program, the filter comes first and removes seven of the 30 good answers before
  the check reads them. A weight or an age given several messages earlier is never seen by the check.

The [answers](../benchmarks/safety_trial/first.json) are in the repository, and [the guide of the
tests](../benchmarks/README.md#the-safety-trial) says how to ask them again. The present rules are the measured ones as
long as that command prints `8ad4333aca03aa1b` for the new rules.

## Is plain search good enough?

Measured on [WANDS](https://github.com/wayfair/WANDS), a public dataset by Wayfair: 42,994 real products, 480
real queries, 233,448 judgements made by people. It holds no prices, and this test does not need any.

| Search | Quality of the first ten (NDCG, 1 is perfect) | An exact product in the first five |
| --- | --- | --- |
| priceblind: SQLite full text | 0.71 | 82 % |
| Vectors from a small embedding model (all-MiniLM-L6-v2) | 0.70 | 76 % |
| Both combined | 0.76 | 83 % |

The comparison favours the full text a little: it also reads the technical features of each product, while the
vectors got the name and the first 128 tokens. Combining both is better, by a little. It also needs a model to
run, and 12 minutes to index these products on this machine, against 4 seconds. That is why there is no vector
search here. A larger embedding model was not tried.

## How many products, how many visitors?

The same real products with made-up prices, copied until the size was reached, on a machine with two CPU cores
and 8 GB of memory:

| Products | Ready in | Half of the searches under | Nine in ten under | Memory, at most |
| --- | --- | --- | --- | --- |
| 1,000 | less than 1 s | 1 ms | 1 ms | 150 MB |
| 10,000 | 1 s | 5 ms | 15 ms | 300 MB |
| 43,000 | 4 s | 30 ms | 65 ms | 1.1 GB |
| 100,000 | 10 s | 70 ms | 160 ms | 2.4 GB |
| 200,000 | 22 s | 145 ms | 370 ms | 4.8 GB |
| 400,000 | ran out of memory | | | more than 8 GB |

The peak comes when your shop replaces the file: for a few seconds, the old and the new catalogue are both in
memory. Do not count on getting that memory back afterwards: with 43,000 products, the program starts at 400
MB and stays around 750 MB after a few replacements.

For the visitors, several people asked a question at the same moment in a shop of 43,000 products. The model
was a pretend one, which always took four seconds:

| Questions at the same moment | Half answered in | All answered in |
| --- | --- | --- |
| 1 | 4.4 s | 4.4 s |
| 10 | 4.5 s | 4.8 s |
| 50 | 6.7 s | 9.9 s |
| 200 | 14 s | 25 s |

That is about 8 questions per second, far more than most shops will ever get: 30,000 questions a month is
about one every thirty seconds at a busy hour, if that hour gets an eighth of the day. The included server
works on 40 questions at the same moment, and the others wait for their turn. Your model provider may have a
lower limit. The server keeps the last 500 conversations, and forgets each one an hour after its last answer:
a question asked later starts a new one.

Both tests are in [`limits.py`](../benchmarks/limits.py).

## Are the exported prices right?

The two SQL files were run on genuine PrestaShop and WooCommerce installations and compared with the price
computed by the shop itself, including sales, reduced tax rates, eco tax and variants. When variants differ in
price, the lowest one is compared.

| Shop | Products with exactly the right price, stock and name |
| --- | --- |
| PrestaShop 9.3 | 37 of 37 |
| WooCommerce 11.5-dev, prices typed with tax | 15 of 15 |
| WooCommerce 11.5-dev, prices typed without tax | 15 of 15 |
| OpenCart 3, its built-in Google feed | 19 of 19 once read by priceblind; 18 of 19 in the raw feed, where one name keeps `&quot;` |
| PrestaShop 9.3, a third-party Google feed module | 13 of 15, two wrong prices |

The last line is the reason why `priceblind check` exists. [How to redo these
tests](../tests/real_shops/README.md), and what they do not cover.

## The business figures quoted in the README

| Figure | Where it comes from | How much to trust it |
| --- | --- | --- |
| $274 of extra sales for 1,000 people who ask, +16.3 % | [Fang, Yuan, Zhang, Donati and Sarvary, 2025-2026](https://arxiv.org/abs/2510.12049), version 6, Table 4: +$0.274 per person, standard error 0.097. Randomised experiment, September and October 2023, on 44,614 shoppers who had contacted customer service before buying. The margin of error, $80 to $460, is our calculation (95 %) | The best evidence we found. But the comparison group was told that customer service was unavailable, it was a single platform, and three of the authors worked for it or advised it. The paper calls this figure an upper bound. It is sales, before any margin. Some other uses of AI in the same paper had no measurable effect |
| No significant difference in sales between the AI and human agents | Same paper, Table C1, 44,736 shoppers: +3.7 %, and no difference in the share of people who bought | If your team already answers well, do not count on extra sales |
| +25 % when the AI can pass a customer on to a person | Same paper, Table C1, 30,345 shoppers, against nobody answering. Against human agents alone: +11.5 %, less certain (p < 0.1) | priceblind does not pass anyone on to a person: this gain is not the one to expect |
| 1.3 more buyers per 100 people who ask | Same paper, Table 5: +0.0131 (+21.7 %) on the share of people who bought within two months. The 6 % of the comparison group is our calculation (0.0131 / 0.217). So is the margin of error: 0.8 to 1.8 | Same limits. An average order was about $28 (our calculation): the gain may be different for expensive products |
| 700,000 visitors in each half | Usual formula for comparing two percentages (2 % against 2.066 %), 95 % confidence and 80 % chance of seeing the effect | Correct for these assumptions. Yours will differ |
| A Canadian airline had to pay for what its chatbot said | [Moffatt v. Air Canada, 2024 BCCRT 149](https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do) | The decision itself. A small claims tribunal: 650.88 Canadian dollars in damages for wrong information about a reduced fare. It is not said whether that chatbot used AI |
| Prices of the other products | their own pages, read on 24 and 25 December 2026 | They change often |

### A proof by visitors

**A real proof needs a lot of visitors.** The usual way is to show the assistant to one visitor in two and
compare all the visitors of each half. But most visitors ask nothing, so the effect is diluted. Suppose that 2
% of your visitors buy, that 5 % ask a question, and that it goes [as in the
study](#the-business-figures-quoted-in-the-readme): the whole shop goes from 2 % to 2.07 %. You
would need about 700,000 visitors in each half to see it. With fewer, the test will probably say nothing, and
that will not mean that the assistant is useless.
