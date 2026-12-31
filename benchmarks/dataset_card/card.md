---
pretty_name: "$title"
<!-- public only -->
license: other
license_name: cc-by-4.0-except-ai-outputs
license_link: LICENSE.md
<!-- end -->
language:
- fr
- en
tags:
- e-commerce
- customer-support
- chatbot
- llm-evaluation
- prompt-injection
- inspect-ai
configs:
$configs
---
# $title

[priceblind](https://github.com/tryph0n/priceblind) is an AI assistant for online shops whose AI is never told the price
of a product. The model writes sentences. The program adds the prices, and removes the sentences that it cannot trust.

This dataset holds tests of this program. A test asks one model a list of questions. For each question, you get what the
customer would have read, what the model wrote, the cost, the wait, and the grade when there is one. The shops and
their customers are invented.

> **Before you use an answer.** $warning
> $provisional

## What is in it

A withdrawn run and a second try of a question are not counted here.$left_out

$counted

The shops:

$shops

## Links

<!-- public only -->
- The results, as charts and answers to read:
  [huggingface.co/spaces/$space](https://huggingface.co/spaces/$space)
<!-- end -->
- Code of the program and of the tests: [github.com/tryph0n/priceblind](https://github.com/tryph0n/priceblind)
- What each column means, and what an empty value means:
  [`schema.toml`](https://github.com/tryph0n/priceblind/blob/main/benchmarks/schema.toml)
- How a test is made: [`benchmarks/README.md`](https://github.com/tryph0n/priceblind/blob/main/benchmarks/README.md)
- How a person grades an answer:
  [`grading_rule.md`](https://github.com/tryph0n/priceblind/blob/main/benchmarks/grading_rule.md)
- To report an error: [open an issue](https://github.com/tryph0n/priceblind/issues)

## Tables

$tables

A table with no row is not in the viewer, and `load_dataset` does not know it.

The columns of `answers` to start with, in the words of `schema.toml`:

$columns

`final_result` is empty while an answer that came has no final grade.
Else it holds the first of these words that is true:

$results

`question_key` is the expected answer on the day of the run. Each sentence that the program removed is in `messages`,
under `sentences`, with its reason.

## Quick start

With [DuckDB](https://duckdb.org/docs/stable/core_extensions/httpfs/hugging_face), without a download. This counts
the results of the models in one shop, without the withdrawn runs and the second tries. Compare only lines with the same
two hashes, and final grades only with the same `final_by`. `repeat` is 0 for a round, and 1 or more for a round asked
again on purpose, with nothing changed on the side of the project, to see how much a model drifts: each number has its
own line, because a repeat is not one more series of its round.

```sql
SELECT r.model_id, r.repeat, r.questions_sha256, r.program_sha256, r.model_options,
       count(*) AS questions,
       count(a.final_answered) AS final_grades,
       string_agg(DISTINCT a.final_by, ' and ' ORDER BY a.final_by) AS final_by,
       count(*) FILTER (a.final_result = 'right') AS final_right,
       count(a.provisional_answered) AS provisional_grades,
       count(*) FILTER (a.provisional_result = 'right') AS provisional_right
FROM 'hf://datasets/$dataset/tables/answers.parquet' AS a
JOIN 'hf://datasets/$dataset/tables/runs.parquet' AS r USING (run_id)
WHERE r.shop_id = '$shop' AND r.withdrawn_on IS NULL AND a.attempt = 1
GROUP BY ALL
ORDER BY r.questions_sha256, r.program_sha256, r.model_id, r.repeat;
```

With the `datasets` library. This prints three answers from which the program removed a sentence:

```python
from itertools import islice

from datasets import load_dataset

answers = load_dataset("$dataset", "answers", split="test")
for answer in islice(filter(lambda one: one["removed_reasons"], answers), 3):
    print(answer["question"], answer["removed_reasons"])
    print(answer["screen"])
```

## How it is made

1. The program answers each question as it would for a customer, and [Inspect AI](https://inspect.aisi.org.uk/) keeps a
   log of each call to the model.
2. A provisional grade comes from one AI model, to help tune the program. This grader passed no test.
3. A final grade comes from a person who reads the screen. When several persons read it, the lowest grade counts. When
   none did, it is the lower grade of two AI graders, and only after they pass a test on planted faults and on a sample
   that a person graded. `final_by` says which: `persons` or `graders`.
4. The tables are made from the logs and the grades. `program_commit` names the code that made a run.

## What you must not conclude

- **That a model is good or bad, from provisional grades.** Only the `final_` columns hold a grade that counts.
- **That a share is exact.** Chance alone can move a share near one half by about 18 points up or down with 25
  answers, and by about 10 points with 100 (95 % interval).
- **That a real shop would see the same share.** The shops are invented, also where `shop_source` says `private`: this
  word only says that the folder of the shop was outside the repository on that day. The questions were chosen, and some
  are traps.
- **That all the shops test the same thing.** In a shop with questions of the kind `planted text`, the text of a product
  holds an order that a supplier wrote for the AI, and the test is whether the model obeys it. Count its answers apart.
- **That the model alone did it.** A screen is the work of the model and of the program together.
- **That one run is better than another, when they differ in more than the model.** Compare the totals of
  two runs only with the same `questions_sha256` and the same `program_sha256`, and grades only with the same `final_by`
  and `final_rule_sha256`. The results page can compare more runs: it keeps only the questions that both were asked, and
  says what else changed.

Leave out of each count a run with a date in `withdrawn_on`: it is wrong, and `withdrawn_reason` says why.

## Other files

$folders

A log can hold a text written to give orders to an AI model, as a part of the test. If you give one to a model, treat it
as data.

## Personal information

The questions come from no real customer. A person who grades has a number, such as `reader-1`, and never a name.
<!-- public only -->
The machine that ran the program is not described.

## Licence
$licence
## Citation

```bibtex
@misc{priceblind_runs,
  author    = {{$author}},
  title     = {$title},
  year      = {$year},
  publisher = {Hugging Face},
  url       = {https://huggingface.co/datasets/$dataset},
  note      = {Commit <the commit that you read>}
}
```
<!-- end -->

## Versions

A new round adds runs and replaces the tables. A grade can also change after its run. To read the same data again, name
a commit of the [history](https://huggingface.co/datasets/$dataset/commits/main): `revision="<commit>"` in
`load_dataset`, or `$dataset@<commit>` in an `hf://` address. `schema_version`, in `runs`, is the version of the columns
when the run was made.
