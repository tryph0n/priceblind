# What does it cost?

For 1,000 people a month who ask three questions each, the AI costs **about one to three dollars a month with
a small model**, and 20 to 70 or more with a large one such as Claude Sonnet or Opus. For Claude, this is only an
estimate. On 26 December 2026 we asked each model two single questions in the demo shop: for each question,
Haiku 5.5 read about 2,490 tokens and wrote 520, Sonnet 5.6 read 2,500 and wrote 260. That makes $1.50 and $23 a
month, and people who ask three questions in a row add about a quarter to what is read. Add the server, and above
all your time.

To do this with your own numbers, use the calculation below.

## The calculation

> questions a month × (tokens read × price of reading + tokens written × price of writing) / 1,000,000

A token is a piece of a word: 100 tokens are about 75 English words. The AI reads far more than it writes: the
instructions, the list of your categories, the products found, and everything already said in the
conversation, again at each question.

## Your own number, without any AI

```bash
uv run priceblind check shop.toml
```

One line says how many tokens the AI would read per question in *your* shop, if people ask three questions
each. The program measures the texts that it would send, and applies factors found in the tests below. Put
this number in the calculation above, with 80 tokens written.

## What we measured

Thirteen conversations of three or four questions, in English and French, in three shops: the coffee shop of
the demo (9 categories, short descriptions), a furniture shop with 5,000 real products of
[WANDS](https://github.com/wayfair/WANDS) (hundreds of categories, long descriptions) and a small bike shop in
French. The questions are in [`benchmarks/tokens.py`](../benchmarks/tokens.py) and the numbers in
[`benchmarks/results`](../benchmarks/results). Ministral 3 3B ran the first eight conversations only.

| Tokens read per question, for people who ask three | Coffee shop | Furniture shop | Bike shop |
| --- | --- | --- | --- |
| Measured with Ministral 3 8B | 2,000 | 3,800 | 1,800 |
| Measured with Ministral 3 3B | 1,800 | 2,600 | |
| Estimated by `priceblind check` | 2,100 | 3,600 | 2,100 |

The bike shop, in French, with 25 products, is the real test of the estimate: it was measured last, and was
not used to find the factors.

The answer itself is short: 80 tokens written. The AI is called 1.7 times per question, because it often asks
for a search first.

**All these numbers are older than the [safety check](how-it-works.md#the-ai-gives-no-safety-advice),** the dollars at
the top of this page too. It adds one call per question: about 1,000 tokens read, and one word written, or more by a model
that thinks first. [Asked for real](measurements.md#does-the-safety-check-remove-what-it-must), it cost $0.0001 with
Haiku 5.5: $0.31 a month for the 3,000 questions above, about a fifth more. With Sonnet 5.6, as many tokens would make
$6, about a quarter more. The instructions of the AI are longer too: the latest ones, on the use and the limits of a
product and on what a supplier says of the shop, add about 355 tokens to each question by the estimate of
`priceblind check`, $0.11 and $2.10 a month for the same questions. This command counts all this, with about 740 tokens
for the safety check: it now gives about 3,500 for the coffee shop.

## Model by model

The calculator (`calculateur.html` in this folder, in French) gives the cost of the models that took [the
test](../benchmarks/README.md): the same questions, asked three times through the whole program in a shop
invented for it, and graded by a person who does not know which model answered. It says which tests a limit
stopped. The others still need a second, longer test before they answer customers. Of a model without a result
it gives only the published price: nobody can say how many tokens a model uses before it is tried.

No model has a result yet. An older try is the only one so far: Ministral 3 8B, on our machine, 44 questions
in the conversations above, 2,762 tokens read and 79 written on average. Nobody graded its answers, so it is not in
the calculator.

The prices, their date and the pages where we read them are in
[`benchmarks/models.toml`](../benchmarks/models.toml).

**Try a paid model yourself**: [one command and a limit in dollars](../benchmarks/README.md). You grade the
answers, and the report then gives the cost of the model, its wait and your grades.

Two things make a model cost more than its price says:

- **It thinks before it answers.** These hidden words are billed as written tokens. Turn the reasoning off
  where the provider allows it, with the options of `models.toml`. Mistral Large 4 always thinks. So does
  Claude Sonnet 5.6, and [its effort](setup.md#claude) sets how much. The figures of Claude on this page come from
  its OpenAI-style address, which takes no effort.
- **It cuts text in smaller pieces.** Anthropic says that its recent models count about 30 % more tokens than
  its older ones.

## How far off can it be?

**The calculator: from a third less to twice as much.** It supposes three questions per person, a server at
10 € a month, and the rate of the euro written in [`benchmarks/models.toml`](../benchmarks/models.toml). Your
categories, your descriptions and your customers are not ours. The bill starts from questions asked alone
and from the first message of the conversations of the test. In a conversation of three, each question reads about a
quarter more, and the bill counts it.

**With the number given by `check`: about 30 % less to 40 % more.** That is the difference between two sizes
of the same model on the same questions, because one searches more often than the other.

What moves the bill most is the model: its price goes from 1 to 20 between Claude Haiku and Claude Sonnet. Then
come a long text about your shop in `info`, long lists of categories, and questions that need a search.

Not counted:

- **The product of the page costs more**, when your pages [give its id](setup.md#the-two-lines-of-your-page). For three
  questions on one page of the demo shop, it adds about 500 tokens to what each question reads, or 1,800 with a
  description of 3,000 characters, the most that the AI gets: computed with the factors of `check`, not measured. The
  description of each page is paid again at each later question of the conversation.
- **Repeated text can be cheaper.** OpenAI charges a tenth for what it has just read, and a quarter more the
  first time. On our conversations, that would halve the price of reading. The bill counts
  everything at the price of a first reading.
- **Data kept in Europe costs 10 % more** at Mistral and OpenAI, for the models that offer it. Anthropic's own
  service only offers a US option.

After a first month, your real bill is worth more than this page.

## The server

| Products | Memory to plan |
| --- | --- |
| up to 35,000 | 1 GB |
| 100,000 | 3 GB |
| 200,000 | 5 GB |

One processor core is enough for most shops: our test machine answered [8 questions per
second](measurements.md#how-many-products-how-many-visitors) with 43,000 products.

**Hosting the model yourself** removes the bill per question, not the cost. Ministral 3 8B, compressed to 4
bits, took about 6 GB of memory and 55 seconds per question on two processor cores. Nobody waits that long:
you need a graphics card. We did not have one to measure with.
