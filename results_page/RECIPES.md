# Change the page

Type each command at the root of the repository. [README.md](README.md) explains the parts and the words of the code.

**See the result** of each one with `uv run --group page python -m results_page see`: start it again after each change.
**Before the commit**, `uv run --group page python -m results_page check` must end with "Every check passed".

## Change a word

1. Search the text that you read on the page: `git grep -n "the text" -- results_page`. Without a match, search a
   shorter piece: a sentence can be made of several texts, or cut on two lines. It is in one of these places:
   - [words/](words/__init__.py), one file for each screen: nearly all the sentences;
   - [measures.py](measures.py): the names of the measures, of the filters and of their values;
   - [site/index.html](site/index.html): the header; [site/data/load.js](site/data/load.js): why the page has no rounds;
   - [site/screens/grade-words.js](site/screens/grade-words.js) and
     [site/screens/grade-form-words.js](site/screens/grade-form-words.js): the French sentences of the page to grade.
2. Change it there only. Keep each part in braces, such as `{total}`: the page fills it.

If a brace is wrong, `check` names the text. A few tests hold a whole sentence: they fail and show the old and the new.

## Change a colour or a size

1. [site/styles/tokens.css](site/styles/tokens.css): `light-dark(light theme, dark theme)`. The charts use them too.
2. Look at the page in the two themes of your system.

`check` reads the contrast of the texts of the main views, but not of the charts. Measure the rest with the tools of the
browser: 4.5 to 1 for a text, 3 to 1 for a line or a mark (WCAG 2.2,
[1.4.3](https://www.w3.org/TR/WCAG22/#contrast-minimum) and
[1.4.11](https://www.w3.org/TR/WCAG22/#non-text-contrast)).

## Change a curve

1. [charts.py](charts.py): the thickness, the points, the texts of the axis, what is over what. It is Altair.
2. Look: `see` also prints the address of a page with only the charts.
3. `uv run --group page python -m results_page charts` writes [site/charts/](site/charts/lines.json). Commit both.

If you forget step 3, a test of `check` fails and gives the command.

## Change a limit

- From how many questions a figure is shown: `FEWEST` and `FEW` in [measures.py](measures.py). The tests with just
  enough questions then fail: correct their number of questions, not only the result.
- How many lines a chart has: `MOST_LINES` in [measures.py](measures.py). For more lines, first give each new one its
  colour and shape, in `LOOKS` and `SHAPES` of [site/parts/marks.js](site/parts/marks.js): without them the page stops.
  Then correct the tests that count the lines. The table "Every measure" has a column for each line: change their number
  and their width in [site/styles/measures.css](site/styles/measures.css), else the table is wider than its place at
  1280 px. For five lines, `minmax(9rem, 10rem) repeat(5, minmax(0, 11.5rem))` fits.
- The weights: [weights.py](weights.py). `check` prints each weight beside its limit. Make the page lighter first.
- The times: [page_tests/measure.py](../page_tests/measure.py). No check runs it: type
  `uv run --group page python -m page_tests.measure` before and after.

## Add a measure

1. [measures.py](measures.py): one `Measure(...)` in the list, where the table of the page must show it. The first one
   is what the page opens with: put yours after it.
2. For a share only, [words/explore.py](words/explore.py): the sentence `seen_` with the key of the measure.

If you forget the sentence, a test of `check` names it. A column that does not exist stops `see`, which names it.

## Add a filter

1. [measures.py](measures.py): one `Filter(...)` in the list, in the order of the column. With `is_more=True`, it goes
   under "More filters". `meaning=` puts a sentence above its values, for a word that a merchant does not know.

Nothing else: the list, its numbers, the address and the queries come from this entry. The column must be in the data
file: if it is not, first add a field. To let a chart have one line for each of its values, add a `Way(...)` too.

## Add a row to the conditions of a comparison

1. [site/calc/conditions.js](site/calc/conditions.js): the name in `CONDITIONS`, where the row must be, and in `OF_RUN`
   what it reads of a run. If it is a setting of the model or of the program, also in `SETTINGS`.
2. [words/conditions.py](words/conditions.py): the words of the row, under the same name.

If you forget the name, the check of the types fails. If you forget the words, the tests in a browser name them. To see
it: in Explore, tick a model, click "Compare with round", then open "All the conditions".

## Add a field to the data file

1. [tables.py](tables.py): the column, if it is not read yet.
2. [fields.py](fields.py): the same name in `OF_A_RUN` or `OF_AN_ANSWER`, and one more in `FORMAT`.
3. [invented/rows.py](invented/rows.py): a value for the invented rows.
4. [site/data/load.js](site/data/load.js): the same `FORMAT`, and the type of the field.
5. [tests/test_results_page_data.py](../tests/test_results_page_data.py): the new number in `known`, first with an empty
   text. The test then fails and shows the value to write.

If you forget one, a test of `check` fails. Only the type is refused later, when a file of `site/` reads the field.
A field that is not a column of the tables is made in [data.py](data.py) and described in `FIELDS`.

## Add a test case

- A count or a sentence: one more `pytest.param` in `tests/test_page_*.py`, with the rows of
  [invented/rows.py](invented/rows.py). To run one file: `uv run --group page pytest tests/test_page_figures.py`.
- A case to look at with `see`: [invented/story.py](invented/story.py). The tests in a browser read the same rounds.
  `see --invented efforts` shows those of one model with several efforts, `see --invented repeat` those of a repeat.
- An answer to grade: [invented/answers.py](invented/answers.py). `see` serves them in `to-grade.json.gz.txt`, but not
  with `--tables`: the site then has no such file.
- A click, a key, a width: `page_tests/`. These tests are slow: only for what the others cannot see.

## Update Altair, vl-convert-python and Vega

Do it in one commit: Altair and vl-convert-python write the forms, and Vega draws them.

1. `uv run --group page python -m page_tests.measure`, and keep the times.
2. [pyproject.toml](../pyproject.toml), group `page`: the two versions. Then type `uv sync --group page`.
3. `uv run --group page python -m results_page charts`. The `$schema` of each form names the major version of Vega that
   it needs: the file of step 4 must have the same one.
4. [site/vendor/libraries.json](site/vendor/libraries.json): the version, the address and the `sha256` of Vega and of
   its interpreter. Take the files in the folder `build` of each package. In the interpreter, replace the one line that
   `changed` gives, and write in `changed` the `published_sha256` of the file before this change. Copy the two licences
   too.
5. Compare the page of the charts before and after, in the two themes, and measure the times again.

If a file is not the one of the list, a test of `check` says so.

## What needs JavaScript

- A calculation that no measure has: [site/calc/figure.js](site/calc/figure.js), and its name in `measures.py`.
- What a chart is given, as the place of its names: [site/parts/lines.js](site/parts/lines.js) and
  [site/parts/shops.js](site/parts/shops.js). A new kind of chart needs such a file.
- What a tab shows, and in which order: [site/screens/](site/screens/tab-content.js).
