# The diagrams

All the diagrams of the project are here, also when another page shows one. Each answers one question.

**Start here:**

- You own a shop: `question-readme`, then `data-sent-and-kept`.
- You install priceblind, or change its code: `question-activity`, `where-it-runs`, then `catalogue-states`.
- You work on the tests of the AI models: `test-chain`.

**You changed the code?** This command names the diagrams to read again, from the lines "Code" below:

```bash
uv run python tests/diagrams.py touched          # your changes since main
uv run python tests/diagrams.py touched HEAD~3   # or since another commit
```

It compares names of files, so it can name a diagram that is still right: read it, and change it only if it is wrong.

| The colour | Who, or what |
| --- | --- |
| White | the customer, or a person who grades |
| Dark blue | priceblind, and the programs of the tests |
| Pale blue | the AI |
| Very pale grey | what belongs to the shop, and files |
| Yellow | a price, and nothing else |

A white box inside a grey one is a part of it. The colour of a diamond, a state or a note has no meaning.

## One by one

### `question-readme`

**Who does what when a customer asks a question, and who sees the price?**

<img src="question-readme.drawio.png" width="520" alt="Sequence: the customer asks priceblind, the AI asks for a search and gets the grinders with no price, it writes a sentence, priceblind checks it and adds the price of the catalogue">

- **Shown on:** [README.md](../../README.md#how-it-works) (planned)
- **Code:** [`priceblind/server.py`](../../priceblind/server.py),
  [`priceblind/assistant.py`](../../priceblind/assistant.py),
  [`priceblind/guard.py`](../../priceblind/guard.py),
  [`priceblind/advice.py`](../../priceblind/advice.py),
  [`priceblind/catalog.py`](../../priceblind/catalog.py),
  [`priceblind/shop.py`](../../priceblind/shop.py),
  [`priceblind/names.py`](../../priceblind/names.py),
  [`priceblind/web/chat.js`](../../priceblind/web/chat.js)

The words on this picture are large, because GitHub makes it narrow on a phone.

### `question-activity`

**Which checks does a question go through, in which order, and what does the customer read when one stops it?**

![Activity: the limits, the search, the checks of each sentence, the safety check, then the price, with what the customer reads at each end](question-activity.drawio.png)

- **Shown on:** [docs/how-it-works.md](../how-it-works.md#when-something-goes-wrong) (planned)
- **Code:** [`priceblind/web/chat.js`](../../priceblind/web/chat.js),
  [`priceblind/server.py`](../../priceblind/server.py),
  [`priceblind/assistant.py`](../../priceblind/assistant.py),
  [`priceblind/guard.py`](../../priceblind/guard.py),
  [`priceblind/addresses.py`](../../priceblind/addresses.py),
  [`priceblind/names.py`](../../priceblind/names.py),
  [`priceblind/advice.py`](../../priceblind/advice.py),
  [`priceblind/safety.py`](../../priceblind/safety.py),
  [`priceblind/catalog.py`](../../priceblind/catalog.py),
  [`priceblind/shop.py`](../../priceblind/shop.py),
  [`priceblind/llm.py`](../../priceblind/llm.py)

1,000 questions a day and 90 seconds are the values of a new shop: `shop.toml` can change them.

### `where-it-runs`

**What runs on which machine, which files does it read, and how do the machines talk to each other?**

![Deployment: the browser, the server of the shop, the server of the assistant with nginx, priceblind, cron and their files, and the AI provider](where-it-runs.drawio.png)

- **Shown on:** [docs/setup.md](../setup.md#3-put-it-on-your-page)
- **Code:** [`priceblind/cli.py`](../../priceblind/cli.py),
  [`priceblind/server.py`](../../priceblind/server.py),
  [`priceblind/assistant.py`](../../priceblind/assistant.py),
  [`priceblind/llm.py`](../../priceblind/llm.py),
  [`priceblind/catalog.py`](../../priceblind/catalog.py),
  [`priceblind/shop.py`](../../priceblind/shop.py),
  [`priceblind/web/chat.js`](../../priceblind/web/chat.js),
  [`priceblind/recipes/`](../../priceblind/recipes/),
  [`docs/setup.md`](../../docs/setup.md)

nginx, cron and systemd are not in the code: `docs/setup.md` says how to set them, so this diagram depends on it.

### `catalogue-states`

**What happens to the prices when a new catalogue file comes, is refused, or does not come?**

![State machine: priceblind does not start with a refused file, a later refused file leaves the previous catalogue in use, and a catalogue that is too old hides the prices](catalogue-states.drawio.png)

- **Shown on:** [docs/setup.md](../setup.md#keep-it-fresh)
- **Code:** [`priceblind/catalog.py`](../../priceblind/catalog.py),
  [`priceblind/shop.py`](../../priceblind/shop.py),
  [`priceblind/cli.py`](../../priceblind/cli.py),
  [`priceblind/assistant.py`](../../priceblind/assistant.py)

### `data-sent-and-kept`

**What goes to the AI, what never does, and who keeps what, for how long?**

![Flows: what the browser, the server and the AI provider send to each other, and what each one keeps](data-sent-and-kept.drawio.png)

- **Shown on:** [docs/how-it-works.md](../how-it-works.md#the-ai-gets-everything-except-the-price) (planned)
- **Code:** [`priceblind/assistant.py`](../../priceblind/assistant.py),
  [`priceblind/guard.py`](../../priceblind/guard.py),
  [`priceblind/barcode.py`](../../priceblind/barcode.py),
  [`priceblind/addresses.py`](../../priceblind/addresses.py),
  [`priceblind/advice.py`](../../priceblind/advice.py),
  [`priceblind/catalog.py`](../../priceblind/catalog.py),
  [`priceblind/server.py`](../../priceblind/server.py),
  [`priceblind/llm.py`](../../priceblind/llm.py),
  [`priceblind/shop.py`](../../priceblind/shop.py),
  [`priceblind/safety.py`](../../priceblind/safety.py),
  [`priceblind/web/chat.js`](../../priceblind/web/chat.js),
  [`docs/setup.md`](../../docs/setup.md)

### `test-chain`

**How does a question of the tests become a published result, and where does a person decide?**

![Activity: from an invented shop to the public dataset and the results page, with what a person, the programs and the AI graders do](test-chain.drawio.png)

- **Shown on:** [benchmarks/README.md](../../benchmarks/README.md#the-whole-test-in-order) (planned)
- **Code:** [`benchmarks/planted_answers.py`](../../benchmarks/planted_answers.py),
  [`benchmarks/graders.py`](../../benchmarks/graders.py),
  [`benchmarks/advice.py`](../../benchmarks/advice.py),
  [`benchmarks/advice.toml`](../../benchmarks/advice.toml),
  [`benchmarks/whole_test.py`](../../benchmarks/whole_test.py),
  [`benchmarks/rounds.py`](../../benchmarks/rounds.py),
  [`benchmarks/trust.py`](../../benchmarks/trust.py),
  [`benchmarks/run.py`](../../benchmarks/run.py),
  [`benchmarks/ways.py`](../../benchmarks/ways.py),
  [`benchmarks/confirm.py`](../../benchmarks/confirm.py),
  [`benchmarks/sample.py`](../../benchmarks/sample.py),
  [`benchmarks/waiting.py`](../../benchmarks/waiting.py),
  [`benchmarks/final.py`](../../benchmarks/final.py),
  [`benchmarks/sheet.py`](../../benchmarks/sheet.py),
  [`benchmarks/second_look.py`](../../benchmarks/second_look.py),
  [`benchmarks/grade.py`](../../benchmarks/grade.py),
  [`benchmarks/calculator.py`](../../benchmarks/calculator.py),
  [`benchmarks/dataset.py`](../../benchmarks/dataset.py),
  [`benchmarks/backup.py`](../../benchmarks/backup.py),
  [`benchmarks/private.py`](../../benchmarks/private.py),
  [`benchmarks/provisional.py`](../../benchmarks/provisional.py),
  [`results_page/__main__.py`](../../results_page/__main__.py),
  [`results_page/tables.py`](../../results_page/tables.py),
  [`results_page/data.py`](../../results_page/data.py),
  [`results_page/make_site.py`](../../results_page/make_site.py),
  [`results_page/check_site.py`](../../results_page/check_site.py),
  [`results_page/send_site.py`](../../results_page/send_site.py)

The name in italics in each box is the command of `benchmarks/`, or of `results_page`.

## Change one

You need [draw.io desktop](https://github.com/jgraph/drawio-desktop/releases) (made with 32.7.4).

1. Open the file `.drawio` and change it. Never change the PNG alone.
2. Run `uv run python tests/diagrams.py export NAME`. Without a name, it exports them all.
3. Look at the PNG in full size, then 830 pixels wide, as GitHub shows it. No text may be cut or touch a line.
4. Correct its lines "Shown on" and "Code" above. `(planned)` marks a page that does not show the diagram yet.
5. Commit the two files together.

The test `tests/test_diagrams.py` stops the CI when a PNG does not come from its source, when a file or a page of this
index does not exist, or when a page shows a diagram that this index does not give.

For a new diagram, add a title and the same lines above. First ask which question it answers, and if one of these can
answer it.

## The notation

The diagrams follow [UML 2.5.1](https://www.omg.org/spec/UML/2.5.1), the standard of the OMG: sequence for
`question-readme`, activity for `question-activity` and `test-chain`, deployment for `where-it-runs`, state machine for
`catalogue-states`, and information flows between nodes for `data-sent-and-kept`.

They leave it in these places, for a reader who does not know UML:

- **No frame with a title** around a diagram: the title on the page does this.
- **The chat box is not a lifeline** of `question-readme`: a fifth column would make the words too small on a phone. The
  picture shows one ordinary question, without the other cases: they are in `question-activity`.
- **The answer under `question-readme`** is not UML. It shows which words come from whom.
- **A running program is an «executionEnvironment»** in `where-it-runs`: UML draws a link between machines or
  environments only, and the links of nginx and priceblind are what the reader looks for.
- **The link of the feed in `where-it-runs`** starts at the file, not at the server that holds it, to show what cron
  gets.
- **The words on the arrows of `question-readme`** tell what each one says, in plain words. They are not the names of
  operations of the code.
- **The 90 seconds and the 6 calls of `question-activity`** are words under the picture, and one exit. The 90 seconds can
  end at any call of the AI. UML has a sign for this, the interruptible region, but it is too hard for this reader.
- **The files of `test-chain`** stand in the flow like steps, to show when each one is made.
- **The arrows between a program and a file** say "reads" or "writes" in plain words, in place of «use».
- **The lists of `data-sent-and-kept`** ("never sent", "hidden or removed", "not hidden") are text in a box: UML has no
  sign for what does not move. «datastore» comes from activity diagrams: it shows what is kept.
