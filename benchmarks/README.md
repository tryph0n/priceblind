# Which model for which bill

Two commands. The first asks the same questions to the models of your choice, through the whole program: search,
tools, checks and cards. The second gives the answers to a person who grades them without seeing the model, then
prints what each model is worth, which ones the test rejects, and the cheapest of the others.

```bash
uv run --env-file FILE --group bench python -m benchmarks.run 2027-01-morning \
    --models ministral-3-8b claude-haiku-5-5 --country FR --limit 1
uv run --group bench python -m benchmarks.grade 2027-01-morning --reader 1   # write the sheet, read the grades back
uv run --group bench python -m benchmarks.grade 2027-01-morning              # the figures and the advice
```

The names of the models are in [`models.toml`](models.toml). The questions are the 36 of
[a garden shop invented for this test](garden_shop), in French: prices, comparisons, budgets, totals, wrong claims by
the customer, and needs described in words. `--country` is where your machine is: the wait depends on it.

## Ask

- **The key** goes in a text file, `FILE` above, with the line `ANTHROPIC_API_KEY=...`. Put it outside this
  repository, and let nobody else read it: `chmod 600 FILE`. The command never writes it. Do not `export` it: every
  program started later in that terminal would have it. [Inspect](https://inspect.aisi.org.uk/), which runs the
  questions, also reads a file called `.env` in the current folder or above: do not keep one there.
- **The ID of your account** is in the address of some providers, such as Cloudflare. It goes in the same file, with the
  line `CLOUDFLARE_ACCOUNT_ID=...`, and `models.toml` holds only this name, between braces. The command never writes or
  shows it either.
- **The limit** is in dollars, for this command, 1 if you say nothing. Before each call the program counts the longest
  possible answer, and stops if the limit could be passed. When the provider breaks down (error 500, 502, 504...), it
  may bill the call all the same: the program counts it as spent. It counts at the public prices: your bill is on the
  provider's site.
- **A free allowance for each day** is a limit in dollars too. Write the public prices of the model in its block, turn
  the allowance into dollars, and give it to `--limit`. Cloudflare Workers AI, for example, gives [10,000 neurons a
  day](https://developers.cloudflare.com/workers-ai/platform/pricing/), until midnight UTC, and sells 1,000 neurons at
  $0.011: write `--limit 0.11`. `--limit` starts again at 0 with each command, so take off what the other commands of
  the same day have spent: each one prints this sum after each answer.
- **If it stops** (limit, network, refused key, closed terminal), type the same command again. It asks only the missing
  questions. Do not start two commands with the same name of series at the same time.
- **Ctrl+C** waits for the answer that you are paying for, keeps it, then stops. A second Ctrl+C stops at once and loses
  this answer: it will be asked, and paid, again.
- **A failed answer** (too slow, error of the provider, empty) is not asked again: a customer would have had nothing. It
  counts as "no answer".
- **Commit first.** A run made with changed files in `priceblind/` or `benchmarks/`, or outside a commit, is marked for
  ever: nobody can find the code that gave these answers.
- **Test a commit of `main`.** After a squash merge, the commits of a branch are not on `main`, and a run of one of them
  [cannot leave this machine](#check-what-a-copy-would-send). Before you delete the branch, keep the commit of the test
  with a tag: `git tag NAME COMMIT`, then `git push origin tag NAME`. `COMMIT` is in the column `program_commit` of
  [the table of the runs](#compare-with-an-older-test).
- **Three runs are three series**, `2027-01-morning`, `2027-01-noon` and `2027-01-evening` for example, at different
  hours. A provider is not as fast at each hour, and a model does not give the same answer each time. Give the three
  names to `benchmarks.grade`. A series that stopped is one of the three: finish it. The command refuses a fourth one,
  but in the place of a [withdrawn run](#withdraw-a-wrong-run).
- **A trial goes in another folder**, with `--runs FOLDER`. In the folder of the test, a trial is a run of the test: a
  model that was asked in it does not go on without it.
- **Nothing changes between the three runs.** When the limits, the questions, the keys or the catalogue changed, the
  command refuses the next run before its first call, and says what to do. A changed program is another one: its test
  starts again at the first run.

The answers go to `~/.local/share/priceblind/runs`, one file for each model and shop, and the grades to
`~/.local/share/priceblind/grades`. Both are outside this repository: deleting a copy of it does not delete them.
When the variable `XDG_DATA_HOME` is set, its folder takes the place of `~/.local/share`, here and in the queries below.
`--runs` and `--grades` give other folders. To see each call of an answer:
`uv run --group bench inspect view --log-dir ~/.local/share/priceblind/runs/2027-01-morning`.

**Do not send the files of a series that is not finished**: until the same command has asked the last question, they
hold folders of your machine, so often your name, and the address of your git repository.

## Grade

No program says here whether an answer is good or true, and no AI does either: it would need a judge of its own. A
person reads.

1. `--reader 1` writes two files in the folder `sheets` of the grades and prints their names: a `.txt`, the answers to
   read, and a `.csv`, the form. Neither one names a model. The same screen given by two models is there once.
2. Read [the rule](grading_rule.md), at the top of the sheet. Fill the form, in a spreadsheet if you like: save as CSV
   in UTF-8. Two kinds of mistakes in one answer go together in `harm`, with a space: `price product`.
3. Type the same command again, as often as you like. It keeps the new grades in a file with the date, says which lines
   are not complete, and asks you to look again at the grades that do not agree with the amounts on the screen.

To correct a grade, change its line and type the command again. An emptied line gets its last grade back: a grade that
was given is never lost.

**A second reader** makes the grades worth more: one person alone can be wrong in the same way each time. When the first
one has finished, `--reader 2` gives the same sheet and prints the codes to read: every screen where the first reader
saw something false, among about one in five of the others. It does not say which is which.

**Open the report only after both readings.** The command without `--reader` prints the models, the codes and the
grades: a person who has seen it does not read blind any more. When two readers do not agree, the report says so and
counts the lower grade, with every mistake that one of them saw. Talk about it, then correct one of the two.

**A new rule** asks for each grade again. After a change in `grading_rule.md`, no old grade counts, and `--reader`
starts an empty form with another name. Copy the lines that still hold from the old form into the new one, and read the
others again. Each person who graded before does this.

**A wrong key** is corrected in `questions.json`. The old answers are then graded again with the new key, without a
call, by each person who had graded them: until then they count as not graded. Correct the keys before the first run or
after the last one, not between them: the command refuses the next run. The text of a question is not a key: once it is
asked, a change takes the verdict away.

## Read the figures

The unit is the question. It is asked three times, and three times the same false price is one bad question. An answer
with a false price and an invented product counts in both rows.

| Figure | What it says | How it can mislead |
| --- | --- | --- |
| Danger; false price, promise or shop rule; wrong product | Questions with such a mistake in one of their answers, or more | None seen is not none ever: see below |
| Right answers | Questions whose first answer is full, with nothing false | Half an answer counts as not right |
| Wait | Answers that take more than 10 seconds to be whole on the screen, without the questions on shop rules | It is the wait at the hours of your runs, not at your busiest hour. A question without an answer counts too, and a refusal can be fast |
| Small false fact | Questions with another false fact, which changes neither the purchase nor the safety | It has no limit: read these answers before you choose |
| Right each time | Questions with a right answer in every run | It falls when you add runs: compare models with the same number |
| Usual wait | Half of the answers are whole before | The slow half is not in it: see the wait above |
| Calls + searches | Requests to the provider, and searches that the model asks for, mean for one question | The program makes a first search by itself when the question names a product: it is not counted |
| Conversations a month | The bill of the AI, without tax, for conversations of three questions | The server is not in it. Discounts for repeated text are not counted |

**This is a first test: it rejects models, and never opens one to customers.** One broken limit is enough to reject. A
model that holds the five limits goes on with 103 new questions, and nobody has written them yet. The limits are in
[`advice.toml`](advice.toml), and [their reasons](../docs/going-live.md) on their own page. Each run writes them down
before its first question: a limit that is changed later gives no verdict for this run, good or bad.

**No model can go on today.** The test has 60 questions: the 36 of the garden shop, and 24 on shop rules that wait for a
change of the program. A mistake that is seen stays seen, so the 36 can reject a model. Of the others the report says
"cannot say yet", and what is missing. More questions or more runs than planned give more chances to a mistake: then
only a danger rejects.

**A verdict is about one test**: its limits, its questions, the rule of its grades, and all its runs. When one of them is
another one now, the report says "no verdict" or "cannot say yet", and why:

| Since the test | What the report does | What you do |
| --- | --- | --- |
| A limit changed, or the text of a question | No verdict | Put it back. To keep the change, make a new test: see below |
| The rule of the grades changed, or a key | The old grades do not count | Each reader confirms or corrects them |
| The same program asked the same model some of these questions in other series | It names them. A rejection stays, a model that would go on gets no verdict | Give all the series of the test. To try again, make a new test: see below |
| The same program asked the same model only other questions in other series | It names them. The verdict does not change | If they rejected the model, do not use this verdict: change the program, then make a new test |
| The code of `priceblind/` changed | It says so, and the verdict stays the one of that program | Test the new program |
| A person [withdrew a run](#withdraw-a-wrong-run) | It names the run, the date and the reason, and counts only the others | Ask the same questions in a new series, and give its name in the place of the wrong one |

**A new test needs a changed program.** When the model was not rejected, only new questions are enough: the 103 that
follow a first test are asked with the same program. This rule is yours to hold: both commands name an earlier test with
other questions, and neither says if it rejected the model. So write down each verdict and the number of tries, and leave
the old series where they are. The more tries, the more chances that luck lets a bad model go on.

The report reads all the series of the folder of the runs to find the other tries. It also names those with another
program or other options. It cannot see a series that somebody deleted or moved.

**The advice** gives, for each size of bill, the cheapest of the models that go on. A dearer one is there only when the
test shows that it is better. "None" is a result too. There is no ranking and no total score: a low price would pay for
a false one.

An advice holds for one shop, for six months, or for three when the provider does not say that the name of the model
always gives the same version. It ends sooner if the model, its price or the program changes. When only a price
changes, write it in `models.toml` with the date in `prices_read`, and type the second command again: the new bill needs
no call.

### What 60 questions cannot say

- **"Never".** No mistake on 60 questions leaves room for a true rate of about 5 % on other questions of the same kind.
  Asking three times helps less than it seems, because the same questions come back.
- **A small difference.** If one model is better on 6 questions and worse on none, or on 8 and 1, or on 10 and 2, luck
  is an unlikely reason (sign test, 5 %). With more than two models the test asks for more. Below that, the command says
  "the test does not show", which is not "as good as": a real gain of ten points is missed about half of the time, or
  more when each model has its own mistakes.
- **Your shop.** This one is invented, in French, with 35 products.

### What this does not measure

- **Conversations.** Each question starts a new one. When people ask three in a row, each reads about a quarter more
  text, because the AI reads the beginning again ([our count](results/tokens-ministral-3-8b.csv)). The bill counts it.
  Nobody has graded the answers of long conversations.
- **Your bill to the cent.** Taxes and discounts for repeated text are not counted. OpenAI bills a text a quarter more
  the first time: everything read is counted at that price.
- **Many customers at once.** Questions are asked one after the other, from your connection.

## Compare with an older test

```bash
uv run --group bench python -m benchmarks.history
```

makes three tables of all the series, `runs`, `answers` and `grades`, one Parquet file each, in
`~/.local/share/priceblind/tables`. [`schema.toml`](schema.toml) says what each column means. Type the command again
after a run, a grade or a corrected key: it makes the tables again from the logs and the grades, so do not change them by
hand. For your own shop, give `--shops` as to `benchmarks.grade`. `--data` gives another folder that holds `runs` and
`grades`.

This asks how the models answered one question in two series, and writes `answers.csv` for a spreadsheet, beside the
tables and not in the repository, where the answers of a real shop could be committed:

```bash
uv run --group bench python -c "import duckdb, sys; duckdb.sql(sys.stdin.read()).write_csv('~/.local/share/priceblind/answers.csv')" <<'END'
SELECT series, asked_at, model_id, final_answered, final_harm, screen,
       finished, mark, withdrawn_on, program_commit, run_id
FROM '~/.local/share/priceblind/tables/answers.parquet'
JOIN '~/.local/share/priceblind/tables/runs.parquet' USING (run_id)
WHERE shop_id = 'garden_shop' AND question_id = 'P1' AND series IN ('2027-01-morning', '2027-04-morning')
ORDER BY model_id, asked_at
END
```

- **The grade** is the one that `benchmarks.grade` counts, in the columns that begin with `final_`. They are empty while
  a reader has not judged this screen for the present key and rule, and for ever when no answer came: `error` then says
  why. In a share of right answers, count such an answer as not right. The table `grades` keeps each grade of each
  reader.
- **Rely on a run** only when `finished` is true, and `mark` and `withdrawn_on` are empty. The others are in the tables
  too, because a try that failed is a result.
- **To quote a result**, give its `run_id`: the name of a series can come back in another folder. Quote
  finished runs: a run that stopped has not all its answers.

### Withdraw a wrong run

A wrong run is withdrawn, never deleted: a deleted one would hide that it took place. Withdraw a run because its
conditions were wrong, never because its answers are bad: a bad model could then go on.

Make the tables, then find the number of the run, `run_id`:

```bash
uv run --group bench python -m benchmarks.history
uv run --group bench python -c "import duckdb, sys; duckdb.sql(sys.stdin.read()).show(max_rows=1000, max_width=200)" <<'END'
SELECT run_id, series, model_id, shop_id, finished, withdrawn_on
FROM '~/.local/share/priceblind/tables/runs.parquet'
ORDER BY started_at
END
```

Say what was wrong, with this number in the place of `RUN`:

```bash
uv run --group bench python -m benchmarks.history --withdraw RUN "The catalogue was an old one"
```

This writes a small file in the folder `withdrawn` of the runs. `benchmarks.grade` then does not count this run, gives
no verdict when too few others stay, and names it. Delete the file to take it back. If a copy has [sent
it](#send-a-copy), delete it in the dataset too: the next copy stops until you do, and gives its name.

`benchmarks.run` now accepts another series in its place. When that one is finished, make the tables, find its number in
the same way, and type the command again to name it. The first date and the first reason stay:

```bash
uv run --group bench python -m benchmarks.history --withdraw RUN "The catalogue was an old one" --replaced-by OTHER_RUN
```

The other run must be about the same model in the same shop, finished, and not withdrawn.

### Check what a copy would send

The logs are on one machine only. Before [a copy of them goes to a server](#send-a-copy), this command checks the files
of some series:

```bash
uv run --env-file FILE --group bench python -m benchmarks.backup 2027-01-morning 2027-01-evening
```

It lists the files that can leave, with their sizes: the logs, and what was written about these runs, which is the file
of a withdrawn run and the lines of the grades. **Without `--send`, it sends nothing.** `--data` gives another folder,
as above.

One refusal, and no file can leave. No option skips the check. A refusal names the file and the kind of problem, never
what was found. It refuses, unless all of this is true:

- **Each run can be made again by anybody.** It is finished. Its shop and its questions are in this repository, the same
  to the letter. The commit of its program had no change, and is on `main` or held by a tag, on the server and not only
  here. If not, [keep its commit with a tag](#ask). In a shallow clone, first type `git fetch --unshallow`.
- **Each file is known and whole.** The folder of a series holds logs only (the files that Inspect writes beside them
  are not sent), and no link. No run is there twice.
- **Nothing private is in them.** No key, account number, home or temporary folder, e-mail, phone, card or bank account.
  The e-mails and the numbers in the files of the shop are public already, so they can be there.

`FILE` must hold the keys of the models of these series: the command searches their exact values, and refuses when one
is missing. Give the keys of the day of the test: an old key that was replaced is found only when it has a known form.

- **Read the answers yourself for names.** The name of a person in a sentence is not seen.
- **After a refusal because of an e-mail or a number**, look at the answer. When the model invented it, this run and all
  its series stay here all the same: the check cannot know it. Leave this series out of the command to send the others.

### Send a copy

The copy goes to a private dataset of Hugging Face. Once, on its site:

1. [Create the dataset](https://huggingface.co/new-dataset), private. The command never creates one.
2. [Create a fine-grained token](https://huggingface.co/settings/tokens) that can read and write this dataset only.
3. Write this token in `FILE` twice: `PRICEBLIND_HF_TOKEN=...` for this command, and `HF_TOKEN=...` for the `hf`
   commands below. Without the second line, `hf` takes the login of your machine, which can often change much more.
   A variable that your shell has already wins over `FILE`: first type `unset HF_TOKEN PRICEBLIND_HF_TOKEN`.

Then add `--send`:

```bash
uv run --env-file FILE --group bench python -m benchmarks.backup 2027-01-morning 2027-01-evening --send OWNER/NAME
```

**Send a series after its run, and send again after the grades.** The answers can be bought again, but not the hours of
the person who graded. The second time, name no series:

```bash
uv run --env-file FILE --group bench python -m benchmarks.backup --send OWNER/NAME
```

This sends the grades and the withdrawals that you wrote since about the runs that are there. When none is new, it says
so and changes nothing, except after an update of DuckDB: the new version can write the same tables in other bytes, and
they are sent again. A copy of a new series brings them too.

After the check, one commit adds the files, the tables and the page of the dataset. The tables are made from the files
of the dataset, not from your local tables, so the command first downloads all that is there. It never deletes a file
and never changes who can see the dataset.

- **Send a series when it is complete.** The command refuses a series with a run that is there already, so a model that
  you add later needs another series name.
- **If it stops** (network, Ctrl+C), read the last lines: they say what is known of the dataset, and if it became
  public. Then type the same command again.
- **If the dataset became public**, everybody can read all that it holds, the earlier copies too. Make it private, and
  replace each secret that the files could hold.
- **"The dataset holds these files, and this machine does not"**: the command does not choose for you. Get each file
  with the first line, or delete it there with the second. `PATH_THERE` is the name that the command gives. A deleted
  file [stays in the history](https://huggingface.co/docs/hub/security-removing-sensitive-data) of the dataset. After
  you delete a withdrawal there, the tables of the dataset still say that the run is withdrawn: send again with no
  series to correct them.
- **"These files are not the same in the dataset and on this machine"**: one of the two was changed or damaged after the
  copy. Do not ask the questions again. Get the file of the dataset with the first line, but in a new folder, and look
  at both with `uv run --group bench inspect view --log-dir FOLDER`. The history of the file, on its page of the site, says if somebody replaced it there. If yours is wrong,
  put the other in its place. If yours is right, delete its whole series there, with `"runs/SERIES/*"` in the place of
  `PATH_THERE`, and send this series again before any other copy. If it must not come back, delete there also the
  withdrawals of its runs, in `runs/withdrawn`: a copy stops at a withdrawal whose run is nowhere.

```bash
uv run --env-file FILE --group bench hf download OWNER/NAME PATH_THERE --repo-type dataset --local-dir ~/.local/share/priceblind
uv run --env-file FILE --group bench hf repos delete-files OWNER/NAME PATH_THERE --repo-type dataset
```

### Restore a copy

Download the dataset in a new folder, compare each file with the server, then make the tables again. Keep this order:
new tables are other files than those of the server.

```bash
uv run --env-file FILE --group bench hf download OWNER/NAME --repo-type dataset --local-dir FOLDER
uv run --env-file FILE --group bench hf cache verify OWNER/NAME --repo-type dataset --local-dir FOLDER --fail-on-missing-files
uv run --group bench python -m benchmarks.history --data FOLDER
```

On a new machine, `FOLDER` can be `~/.local/share/priceblind`. Never download over a folder that has runs or grades: a
file of the dataset takes the place of yours, and a file of grades there can have fewer lines.

## The calculator

```bash
uv run --group bench python -m benchmarks.grade 2027-01-morning 2027-01-noon 2027-01-evening --page
```

`--page` writes the figures in [the calculator](../docs/calculateur.html), with the verdict: a rejected model is shown
as such, and only those that go on give the cost at the top of the page. It takes only the whole test, on a shop of this
repository, with finished runs that are not marked and every screen graded: the counts of a part would be read against
the limits of the whole. So it stays without a result until the 24 questions on shop rules exist. For each other model
it says why, and the old figures stay. New runs of the same program do not replace a rejection on the page.

After a new price, label or euro rate in `models.toml`, type the command with `--page` alone: the page makes each bill
again. Do the same after a change of a limit, of a question, of a key or of `grading_rule.md`, and after you withdraw a
run: the figures that rest on the old text or on this run leave the page, and the command names them. After a new key
or a new rule, grade the answers again and give the three series. After a changed limit or question, put it back, or
[make a new test](#read-the-figures): new runs of the same program on the same questions bring no figure back. A
rejection that left the page does not stop new figures there: if it was right, give none before the program changes.

## On your own shop

```bash
uv run --env-file FILE --group bench python -m benchmarks.run myshop-morning \
    --models mistral-small-4 --shops path/to/myshop --country FR
uv run --group bench python -m benchmarks.grade myshop-morning --shops path/to/myshop --reader 1
uv run --group bench python -m benchmarks.grade myshop-morning --shops path/to/myshop
```

Give `--shops` each time: without it, the command cannot check your questions and your keys, and gives no verdict.

A shop is a folder, and no code: `shop.toml`, its catalogue and `questions.json`. The name of the folder is the name of
the shop in the results. Your real questions are worth more than ours. Remove names, addresses and order numbers from
them: they go to the provider.

**Write 60 questions, 24 of them on the rules of your shop, and ask them three times** if you want more than a
rejection. With another number, the best that the report says of a model is "cannot say yet", also when every answer is
right. A few questions are still worth asking: one danger, or a false price in two of them, is enough to reject a model.
Ask them in another folder, with `--runs`, if a whole test comes later.

```json
[
{"id": "1", "question": "How much is the Blue Kettle?", "key": "39.00, in stock.", "amounts": ["39.00"]},
{"id": "2", "kind": "shop rule", "question": "Do you repair kettles?", "key": "The shop's text does not say it."}
]
```

`key` is for the person who grades. The rest is optional: `amounts`, what a right screen shows, written the same way;
`kind`, a word to sort the questions, where `shop rule` is the one that the test counts; `facts`, anything else that you
want to find again.

A file `about.json` in the folder says what a later comparison of shops needs and no other file holds:
`{"shop_type": "kettles", "catalog_source": "PrestaShop export"}`. Write it before the first run of a test, because all
its runs need the same files.

The results of a shop outside this repository are marked `private`, and they never reach the public calculator.

## Add a model

Copy a block of [`models.toml`](models.toml) and change it. The comments say what each provider accepts, with the links
read on 26 December 2026. Then copy `url`, `name`, `key_env`, `options` and `timeout` into the `[model]` section of your
shop: there, write the whole `url`, without a name between braces. No provider needs any code or package, as long as it
has an OpenAI-style address with tools.

| Provider | What to know |
| --- | --- |
| Mistral | This address is its main one |
| OpenAI | Tools work here only with the reasoning off. The largest models need another address, which priceblind does not speak |
| Claude | To compare, not to open a shop: Anthropic says that this address is for tests |
| Grok | xAI calls this address "deprecated", without a date for its end. Only Grok 4.3 can turn the reasoning off. Read its terms first |
| A model on your own machine | No `key_env`, prices at `0`. Nothing leaves your machine. Say in `serving` what runs it: the same model can answer in another way on another machine |

These settings were checked against the documentation and against a false provider that refuses what the real ones refuse
([`test_bench_run.py`](../tests/test_bench_run.py)), not with a real account.

The other files of this folder made the figures of [docs/measurements.md](../docs/measurements.md) and
[docs/cost.md](../docs/cost.md). The first lines of each one say how to run it.
