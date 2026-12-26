# What does it cost?

For 1,000 people a month who ask three questions each, the AI costs **about one to three dollars a month with
a small model**, and 20 to 70 or more with a large one such as Claude Sonnet or Opus. Add the server, and
above all your time.

[The calculator](https://tryph0n.github.io/priceblind/calculateur.html) (in French) does this with your own
numbers.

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
each. The program measures the texts that it would send, and applies factors found in the tests below. Type
this number in the calculator.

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
| Estimated by `priceblind check` | 2,000 | 3,400 | 2,000 |

The bike shop, in French, with 25 products, is the real test of the estimate: it was measured last, and was
not used to find the factors.

The answer itself is short: 80 tokens written. The AI is called 1.7 times per question, because it often asks
for a search first.

## Model by model

[The calculator](https://tryph0n.github.io/priceblind/calculateur.html) has the table, in French. Prices were
read on the providers' own pages ([Mistral](https://docs.mistral.ai/inference/pricing),
[OpenAI](https://developers.openai.com/api/docs/pricing),
[Anthropic](https://platform.claude.com/docs/en/about-claude/pricing)) and checked on a second official page.
They are in [`benchmarks/modeles.toml`](../benchmarks/modeles.toml), which says when.

**You can measure a paid model yourself.** With your key, `uv run python -m benchmarks.mesurer` asks it 66
questions, costs a few cents for a small model, and updates the table ([guide, in
French](../benchmarks/LISEZMOI.md)). A measured model replaces its estimate. For the others:

- **« Dès » ("from")** before a cost means that the model thinks before it answers, and that we found no way
  to turn this off at the address used by priceblind. These hidden words are billed as written tokens, and
  nobody publishes how many there will be. The highest figure after « IA seule » ("AI alone") supposes that
  the model goes to the limit set by priceblind, 600 tokens per call.
- **A cost without « dès »** supposes that the reasoning is off, with the options given in the [setup
  guide](setup.md#2-give-it-a-model).
- **Claude** is there to compare. Anthropic says that this address is for tests, not for production.
- **The larger OpenAI models** are not in the table: their pages say that they do not call tools at this
  address, or do not say that they do.

## How far off can it be?

**With the calculator's starting values: from a third less to twice as much.** Your categories, your
descriptions and your customers are not ours.

**With the number given by `check`: about 30 % less to 40 % more.** That is the difference between two sizes
of the same model on the same questions, because one searches more often than the other.

What moves the bill most, in order:

| | Effect on the tokens read |
| --- | --- |
| The model you choose | none, but its price goes from 1 to 40 |
| A 3,000-character text about your shop in `info` | 25 to 50 % more |
| 40 long category names instead of 9 short ones | about 45 % more |
| Everybody asks something that needs a search | about 45 % more |
| Descriptions of 300 characters instead of 130 | about 20 % more. Beyond 300, no effect: search results are cut there |

And what we could not check:

- **Each provider cuts text in its own way.** We counted with Mistral's. OpenAI's public tokenizer gave 5 %
  fewer tokens on the same texts. Anthropic says that its recent models count about 30 % more tokens than its
  older ones: we added 30 % for Claude.
- **Repeated text can be cheaper.** OpenAI charges less for what it has just read. On our conversations, that
  would halve the price of reading. It is not counted here.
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
