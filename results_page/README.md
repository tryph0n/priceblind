# The page of the results

This folder makes the page that shows what AI models answered to the customers of invented shops:
[see it with one model](https://sam-bot-priceblind-tests.static.hf.space/#explore?models=anthropic%2Fclaude-haiku-5-5).
It is a static site: Python writes the data, the browser counts and draws, and no server works behind it.

To change something, open [RECIPES.md](RECIPES.md).

## From the tables to the screen

```
the tables of the public dataset: runs.parquet, answers.parquet
      |  tables.py reads them, rounds.py groups the runs, data.py writes the rows,
      v  with the entries of measures.py and the texts of words/
one data file, compressed: rows, measures, filters and words, but no figure
      |  site/data/ loads it
      v
site/calc/ counts   <--   site/state/ holds what the visitor chose, which is also the address
      |
      v
site/screens/ shows it, with site/parts/ and the chart forms that charts.py wrote in site/charts/
```

The figures are counted in the browser because a visitor filters as they like. A folder of `site/` may import only what
comes before it in this order: data, calc, state, screens. Biome refuses the rest.

## The commands

Type them at the root of the repository. You need [uv](https://docs.astral.sh/uv/) and
[Node.js](https://nodejs.org/en/download). Once, to install the tools of the checks:

```bash
npm ci --prefix results_page
uv run --group page playwright install --with-deps chromium
```

Then these three. `see` shows the page with invented rounds, at the address that it prints. It keeps the files as they
were when it started: after a change, press Ctrl-C and start it again. With `--tables FOLDER/tables`, it shows the real
rounds of a copy of the dataset (see the end of this page). With `--invented repeat` or `--invented efforts`, it shows
the invented rounds of a repeat, or of three efforts of one model. `charts` writes the forms of the charts after a
change of `charts.py`, to commit them. `check` runs what the CI runs for this folder, but for the browser WebKit; the CI
also runs the tests of the whole project.

```bash
uv run --group page python -m results_page see
uv run --group page python -m results_page charts
uv run --group page python -m results_page check
```

`uv run --group page python -m page_tests.pictures` takes eight pictures of the page, in the two themes and on a phone,
for you to look at. The CI keeps those of each run.

## The files

| Where | What it holds |
| --- | --- |
| [measures.py](measures.py) | The measures, the filters, the ways to draw, and from how many questions a figure is shown |
| [words/](words/__init__.py) | The words of the page, one file for each screen |
| [charts.py](charts.py) | The look of the two charts, in Python with Altair |
| [tables.py](tables.py), [rounds.py](rounds.py), [data.py](data.py) | Read the tables, group the runs in rounds, write the data file |
| [fields.py](fields.py) | Each field of the data file: its type, its sense, and what empty means |
| [to_grade.py](to_grade.py) | The file of the answers that a person grades on the page: each field, an example, and how it is made |
| [series_to_grade.py](series_to_grade.py) | Reads the series that this person grades, or refuses it |
| [efforts.py](efforts.py) | The effort of each run, its words, and what a provider uses when a run sets none |
| [example.py](example.py) | The code to copy that the tab Data shows |
| [weights.py](weights.py) | The limits of weight of the page |
| [\_\_main\_\_.py](__main__.py), [make_site.py](make_site.py) | The commands, and the folder of the site that `see` and `build` make |
| [check_code.py](check_code.py) | What `check` runs |
| [check_site.py](check_site.py), [send_site.py](send_site.py) | What must be true before a file is published, then the sending |
| [viewer.py](viewer.py) | The viewer of Inspect AI, which shows the full record of an answer |
| [package.json](package.json), [package-lock.json](package-lock.json) | The versions of the two tools that check the JavaScript |
| [biome.json](biome.json), [jsconfig.json](jsconfig.json), [ruff.toml](ruff.toml) | Their rules, and those of ruff for this folder |
| [invented/](invented/story.py) | The invented rounds of `see` and of the tests, an invented repeat and invented efforts apart from them, [invented answers to grade](invented/answers.py), and a page with only the charts |
| [site/index.html](site/index.html), [site/early.js](site/early.js), [site/main.js](site/main.js) | What the browser opens first, and the header with its texts |
| [site/noter.html](site/noter.html), [site/noter.js](site/noter.js) | The page where a person grades answers by hand, in French. It loads the answers to grade and never the results. [keys.js](site/calc/keys.js) says what each key of the keyboard does |
| [site/README.md](site/README.md) | The card of the site on Hugging Face |
| [site/data/](site/data/load.js) | Loads the data files, and describes them for the JavaScript |
| [site/calc/](site/calc/lines.js) | The counts, [what a grade given by hand needs](site/calc/grade.js), and [the text](site/calc/copied-text.js) that `benchmarks/fill_form.py` reads, with no page: a test runs them in Node.js |
| [site/state/](site/state/state.js) | What the visitor chose, and the address that holds it. [notebook.js](site/state/notebook.js) keeps in the browser the grades given by hand, through [storage.js](site/state/storage.js). [copies.js](site/state/copies.js) keeps what was copied of them, and [former.js](site/state/former.js) finds the grades of the sets of before |
| [site/screens/](site/screens/tab-content.js) | What each tab shows. The files `grade-*.js` draw the page to grade, with its French words: [those of a grade](site/screens/grade-form-words.js), [those of the copy](site/screens/grade-send-words.js), [the rule of grading](site/screens/grade-help-words.js) and [the others](site/screens/grade-words.js) |
| [site/parts/](site/parts/dom.js) | The pieces that several screens use: a chart, a list, a mark |
| [site/styles/](site/styles/tokens.css) | The look. Each colour and size is in `tokens.css` |
| [site/charts/](site/charts/lines.json) | Written by the command `charts`: never change it by hand |
| [site/vendor/](site/vendor/libraries.json) | The library that draws the charts, with its versions and licences |

The first lines of each script and style of `site/` say what it does. The tests are in `tests/`:
`test_results_page_*.py` for the Python and `test_page_*.py` for `site/calc/` and `site/state/`. Those in a browser are
in `page_tests/`.

## The words of the code

- **Run**: one model asked in one shop. **Round**: the runs of one version of the program, asked in the same way.
- **Effort**: how much a run asked its model to work on each answer. Each effort of a model has a round of its own, so
  that no figure adds two of them up. Each provider writes it in another form: only `split_effort` of
  [benchmarks/models.py](../benchmarks/models.py) knows them, and the page reads it through [efforts.py](efforts.py).
- **Repeat**: an older round asked again on purpose, with the same program and settings, to see if the answers change.
  It is a round of its own on the page, with the next number and a sentence that names the round that it asks again. The
  page never puts a repeat in the place of a round by itself. Its runs have `repeat` above 0, and no field names the
  older round: [calc/repeats.js](site/calc/repeats.js) finds it by its settings.
- **Question line**: one question of one model in one round and one shop. Each figure is made from these lines.
- **Measure**: a figure that the page can draw. **Filter**: a choice of lines. **Way to draw**: what is along the chart.
- **Form**: a chart without its figures. **View**: all that a visitor chose. The address of the page holds it.
- **Provisional grade**: one AI gave it and nobody checked it. **Source**: who graded. Two sources are never added up.

## Something is wrong: where to look

| What you see | Where to look |
| --- | --- |
| "This page and its data do not go together" | The two numbers `FORMAT`, in `fields.py` and in `site/data/load.js`, differ |
| "The rounds came in a form that this page cannot read" | The console of the browser: it names a word or a value that is missing |
| "De nouvelles réponses sont arrivées", on the page to grade | The site has another set of answers, and this browser still holds grades of the one before. Copy them there: they name their own set, and `benchmarks/fill_form.py` puts them in its form |
| "Ce navigateur ne garde pas vos notes", on the page to grade | The browser refuses to save: a private window, a frame of another site or a full disk. The page still holds the grades until it closes, and its button copies them |
| "Le navigateur refuse la copie", on the page to grade | The browser gives no access to the clipboard: a setting, or a frame of another site. The text is under the sentence, selected, and the page also saves it in a file |
| "La note gardée pour la réponse 12 est illisible", on the page to grade | The entry `priceblind.notes.<set>.12` of `localStorage`, then `site/calc/saved-grade.js` |
| "Le fichier des réponses est abîmé", on the page to grade | The console of the browser, then `site/data/to-grade.js` |
| Your change is not on the page | Start `see` again |
| The page is right with `see` and old online | It was not sent again, or your browser keeps the old files: reload |
| A figure looks false | "Same query in SQL", under the view, gives its rows from the public tables |
| A test fails in the CI only | Download `page-tests-failures` from the CI run, then `uv run --group page playwright show-trace FILE` |

## Publish, and undo

The page changes online only when you send it, from the branch `main`: `build` refuses a file that is not on the server.
The first `hf` command prints the commit of the dataset, which is `HASH` in the next ones. `FOLDER` and `OUT` are new
folders outside the repository.

```bash
git switch main && git pull
uv run --group page hf datasets info sam-bot/priceblind-runs --expand sha
uv run --group page hf download sam-bot/priceblind-runs --repo-type dataset --revision HASH --local-dir FOLDER
uv run --group page python -m results_page build --tables FOLDER/tables --logs FOLDER/runs --commit HASH --out OUT
uv run --env-file FILE --group page python -m results_page send --site OUT --logs FOLDER/runs
```

`FILE` has one line, `PRICEBLIND_HF_TOKEN=...`: a [token](https://huggingface.co/settings/tokens) that can write the
Space of the page. The last command says what changes and sends nothing: type it again with `--public` to publish.
Everybody can then read it, and copies can stay.

To grade a finished series on the page before its runs are in the dataset, add `--to-grade RUNS SERIES` to `build`: the
folder of the runs, then the name of the series. The site then holds its answers too, in `to-grade.json.gz.txt`, with no
word on who gave them, and the page `noter.html` shows them. `build` refuses a series whose runs are in the tables, and
a shop, a question or an expected answer that is not on the branch `main` of the server. Publish without this option
once the grades are given: the file leaves the site.

To undo, take your change back on `main` (`git revert`, pull request, merge), then publish again in the same way. An
older checkout is refused, because its files are no longer those of `main`.
