---
title: priceblind tests
short_description: Test results of a shop assistant never told a price
colorFrom: blue
colorTo: blue
sdk: static
app_file: index.html
header: default
license: mit
datasets:
  - sam-bot/priceblind-runs
---

# priceblind tests

This page shows the results of the tests of [priceblind](https://github.com/tryph0n/priceblind), an AI shop assistant
whose AI never gets a price: the program writes the prices. Each round asks one or more AI models the same questions.

- AI models wrote the answers, and a fact in them can be false. The shops, their products and their prices are invented.
- A provisional grade is what one AI said of an answer. No person checked it, and it proves nothing about a model.
- The rounds, the grades and the full records are in
  [the dataset](https://huggingface.co/datasets/sam-bot/priceblind-runs), which says how each grade is made.

## Licence

The code of the page is under the [MIT licence](https://github.com/tryph0n/priceblind/blob/main/LICENSE), as the
[viewer of Inspect AI](https://inspect.aisi.org.uk/log-viewer.html) that opens the full records. The fonts have their
own licence, in `fonts/OFL.txt`, and the libraries that draw the charts have theirs, in `vendor/`.

[The licence of the dataset](https://huggingface.co/datasets/sam-bot/priceblind-runs/blob/main/LICENSE.md) holds for the
results on the page too: CC BY 4.0 for the questions, their expected answers, the grades given by a person and the
measures, and no licence on what an AI model wrote. Name the source as `tryph0n`, with a link to the dataset.
