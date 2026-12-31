"""The page of the dataset, and its licence. The page is dataset_card/card.md: this module puts in it what changes.

A count, a day, a name of a model or of a shop, and each sentence that a later round can make false are calculated
here from the files of the dataset, so nobody has to edit the page after a round. One thing is not in them: the names
of the AI graders of the final grades, read from graders.toml. With many rounds the page stays short: the detail is in
the tables. The texts that go with a table or a folder are in dataset_card/parts.toml, and those that the results page
shows too are in credit.py.

In card.md, `$name` is a calculated part, and what is between the lines `public only` and `end` is left out of the page
of a private dataset.
"""

import re
import tomllib
from collections import Counter, defaultdict
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from string import Template

from benchmarks import credit, figures, final, graders, rounds, schema
from benchmarks.stop import Stop, read

FOLDER = Path(__file__).with_name("dataset_card")
# CC BY alone would also let anybody train a model with the answers, and the terms of some providers forbid this to
# their customers, who include the owner. Creative Commons asks to mark what a licence does not cover ("Considerations
# for licensors", in the legal code of CC BY 4.0), and a licence cannot be taken back: in doubt, a part is not covered.
# Hugging Face has no name for a licence with an exception, so it is `other`, with its text in a file:
# https://huggingface.co/docs/hub/repositories-licenses
LICENCE = FOLDER / "licence.md"
MODELS_SHOWN = 15
KINDS_SHOWN = 5
PUBLIC_ONLY = re.compile(r"^<!-- public only -->\n(.*?)^<!-- end -->\n", re.DOTALL | re.MULTILINE)


def write(name, is_public, tables, folder):
    """The page. Its metadata: https://huggingface.co/docs/hub/datasets-manual-configuration

    name: OWNER/NAME of the dataset. is_public: a private one has no licence, and its logs describe the machine. tables:
    those of `history.write_tables`. folder: all the files of the dataset.
    """
    parts = read(FOLDER / "parts.toml", lambda path: tomllib.loads(path.read_text(encoding="utf-8")))
    # The answers first: `load_dataset` with no name, and the viewer, open the first one that has a row.
    tables = sorted(tables, key=lambda table: table.name != "answers")
    rows = {table.name: table.rows for table in tables}
    columns = schema.load()["answers"]
    kept, answers = keep_counted(rows["runs"], rows["answers"])
    runs, repeats = [run for run in kept if not run["repeat"]], [run for run in kept if run["repeat"]]
    answers = keep_answers_of(runs, answers)
    left_out = ""
    if runs:
        counted = f"{count(runs, answers, repeats)}\n\n{describe_grades(runs, answers, folder)}"
        if repeats:
            left_out = (
                " A run of a repeat is counted in its own column only: a repeat is a round asked again on purpose,"
                " to see how much a model drifts, and not one more series of its round."
            )
    else:  # the shops are those of the runs that do not count: there is nothing else to describe
        counted = (
            "No round of this dataset is counted: the only runs that count are repeats."
            if kept
            else "Each run of this dataset is withdrawn."
        )
        runs, answers = rows["runs"], rows["answers"]
    page = PUBLIC_ONLY.sub(r"\1" if is_public else "", (FOLDER / "card.md").read_text(encoding="utf-8"))
    return Template(page).substitute(
        dataset=name,
        page=credit.VIEW,
        author=credit.AUTHOR,
        title=credit.TITLE,
        warning=credit.WARNING,
        provisional=credit.PROVISIONAL,
        configs=list_subsets([table.name for table in tables if table.rows]),
        counted=counted,
        left_out=left_out,
        shops=describe_shops(runs, answers),
        shop=choose_shop(runs, answers).replace("'", "''"),
        tables=draw_table(
            ["Table", "One row is", "Rows", "File"],
            [
                [f"`{table.name}`", parts["tables"][table.name], len(table.rows), f"`tables/{table.name}.parquet`"]
                for table in tables
            ],
        ),
        columns=draw_table(
            ["Column", "What it holds"],
            [[f"`{one}`", columns[one]["means"].partition(". ")[0]] for one in parts["first_columns"]],
        ),
        results=list_results(columns["final_result"]["means"]),
        folders=draw_table(
            ["Folder", "What it holds"],
            [[f"`{form}/`", text] for form, text in parts["folders"].items() if any(folder.glob(form))],
        ),
        year=max(map(day_of, rows["runs"])).year,
        licence=f"\n{read_licence()}",
    )


def write_licence():
    """The file that `license_link` names, with the words of the page."""
    return f"# Licence of this dataset\n\n{read_licence()}"


def read_licence():
    return Template(LICENCE.read_text(encoding="utf-8")).substitute(author=credit.AUTHOR)


def list_subsets(filled):
    """filled: the names of the tables with a row. The `datasets` library, which the viewer of the site rests on, stops
    with an error at a table without one. The split has a name because the usual one is `train`.
    """
    first, *others = [
        f"- config_name: {name}\n  data_files:\n  - split: test\n    path: tables/{name}.parquet" for name in filled
    ]
    return "\n".join([f"{first}\n  default: true", *others])


def keep_counted(runs, answers):
    """The runs that are not withdrawn, and the first try of each of their questions: what the report counts too."""
    kept = [run for run in runs if not run["withdrawn_on"]]
    return kept, keep_answers_of(kept, figures.keep_first_tries(answers))


def keep_answers_of(runs, answers):
    """The answers of these runs."""
    names = {run["run_id"] for run in runs}
    return [answer for answer in answers if answer["run_id"] in names]


def split_effort(options):
    """(the effort that a run asked of its model, as `medium` or `none`, and its other options).

    options: those of the model, as `options` of models.toml. The effort is None when the run did not set one. Each
    provider has its own place for it: only this function knows them.
    """
    # Anthropic: https://platform.claude.com/docs/en/build-with-claude/effort
    # OpenAI, and those that copy its API: https://developers.openai.com/api/docs/guides/reasoning
    others = dict(options)
    config = dict(others.pop("output_config", {}))
    effort = config.pop("effort", None) or others.pop("reasoning_effort", None)
    return effort, others | ({"output_config": config} if config else {})


def count(runs, answers, repeats):
    """One line for each effort of each model, for the last models tested when there are many: this table must stay
    short. Two efforts are never added up: they give other answers, at another cost.

    runs: the rounds. repeats: the runs of the repeats, counted in a column of their own, which is there only when a
    repeat is. A repeat adds nothing else: it would make a model look more tested than it is.
    """
    groups, asked = defaultdict(list), defaultdict(list)
    tested_of = {run["run_id"]: find_tested(run) for run in runs}
    for run in runs:
        groups[tested_of[run["run_id"]]].append(run)
    for answer in answers:
        asked[tested_of[answer["run_id"]]].append(answer)
    repeated = Counter(map(find_tested, repeats))
    last_days = {}
    for run in runs:
        last_days[run["model_id"]] = max(day_of(run), last_days.get(run["model_id"], day_of(run)))
    shown = sorted(last_days, key=lambda model: (last_days[model], model), reverse=True)[:MODELS_SHOWN]
    lines = []
    for tested, found in sorted(groups.items()):
        model, effort = tested
        if model not in shown:
            continue
        no_final = [answer for answer in asked[tested] if answer["final_answered"] is None]
        only_provisional = [answer for answer in no_final if answer["provisional_answered"] is not None]
        days = list(map(day_of, found))
        line = [
            f"`{model}`",
            f"`{effort}`" if effort else "not set",
            len({run["shop_id"] for run in found}),
            len(found),
        ]
        if repeats:
            line.append(repeated[tested])
        line += [min(days), max(days)]
        lines.append([*line, len(asked[tested]), len(asked[tested]) - len(no_final), len(only_provisional)])
    heads = ["Model tested", "Effort", "Shops", "Runs", *(["Runs of repeats"] if repeats else [])]
    heads += [
        "First day (UTC)",
        "Last day (UTC)",
        "Questions asked",
        "With a final grade",
        "With a provisional grade only",
    ]
    table = (
        f"{draw_table(heads, lines)}\n\nEffort: how much a run asked the model to work on each answer. When a run did"
        " not set it, the provider chose."
    )
    if not (others := len(last_days) - len(shown)):
        return table
    left = "1 model" if others == 1 else f"{others} models"
    return f"{table}\n\nNot shown here: {left} tested earlier. The table `runs` names each model."


def find_tested(run):
    """What a line of the table counts: (the model, its effort, empty when the run did not set it)."""
    return run["model_id"], split_effort(run["model_options"])[0] or ""


def describe_grades(runs, answers, folder):
    """What to know of the grades before a figure is read. Each sentence is there only when the tables make it true."""
    model_of = {run["run_id"]: run["model_id"] for run in runs}
    came = [answer for answer in answers if answer["error"] is None]
    sources = Counter(answer["final_by"] for answer in came if answer["final_by"])
    if not sources:
        said = ["**No answer has a final grade.**"]
    elif sources.total() < len(came):
        said = [f"**A final grade is there for {sources.total()} of the {len(came)} answers that came.**"]
    else:
        said = ["**Each answer that came has a final grade.**"]
    if sources[final.PERSONS]:
        said.append(f"Final grades by persons: {sources[final.PERSONS]}.")
    provisional = {
        (answer["provisional_reader"], model_of[answer["run_id"]]) for answer in answers if answer["provisional_reader"]
    }
    graded = set(provisional)
    if sources[final.GRADERS]:
        names = find_final_graders(folder)
        said.append(f"Final grades by two AI graders, {say_names(names)}: {sources[final.GRADERS]}.")
        models = {model_of[answer["run_id"]] for answer in came if answer["final_by"] == final.GRADERS}
        graded |= set(product(names, models))
    if provisional:
        said.append(f"The provisional grades come from {say_names(reader for reader, _ in provisional)}.")
    if biased := [reader for reader, model in graded if maker_of(reader) == maker_of(model)]:
        said.append(f"Graders that graded a model of their own maker, which can bias a grade: {say_names(biased)}.")
    return " ".join(said)


def find_final_graders(folder):
    """The two AI graders whose grades count, as developer/model. The last judged round has the names of their
    blocks of graders.toml, and no table names them.
    """
    last, _ = rounds.load_judged(folder)
    blocks = graders.load()["models"]
    names = [name for name, _ in last["graders"]]
    if gone := [name for name in names if name not in blocks]:
        raise Stop(f"{graders.SETTINGS} needs the block of each grader whose grades count: {', '.join(gone)}")
    return [blocks[name]["model_id"] for name in names]


def describe_shops(runs, answers):
    """One line for each shop, from the tables alone: a new shop needs no text."""
    found, asked = defaultdict(list), defaultdict(set)
    shop_of = {run["run_id"]: run["shop_id"] for run in runs}
    for run in runs:
        found[run["shop_id"]].append(run)
    for answer in answers:
        if answer["question_kind"]:
            asked[shop_of[answer["run_id"]]].add((answer["question_id"], answer["question_kind"]))
    lines = []
    for shop, its_runs in sorted(found.items()):
        products = say_range(run["shop_products"] for run in its_runs)
        languages = say_names(run["shop_language"] for run in its_runs)
        kinds = Counter(sorted(kind for _, kind in asked[shop])).most_common(KINDS_SHOWN)
        most = f". Most common questions: {', '.join(kind for kind, _ in kinds)}" if kinds else ""
        lines.append(f"- `{shop}`: {products} products, language {languages}{most}.")
    return "\n".join(lines)


def choose_shop(runs, answers):
    """The shop of the first example: the one with the most answers."""
    shop_of = {run["run_id"]: run["shop_id"] for run in runs}
    asked = Counter(shop_of[answer["run_id"]] for answer in answers)
    return max(sorted(set(shop_of.values())), key=lambda shop: asked[shop])


def list_results(means):
    """The words of `final_result`, from its text in schema.toml: `word: what it says`, one sentence for each."""
    found = re.findall(r"(?<=[.:] )(\w+): ([^.]+)", means)
    return "\n".join(f"- `{word}`: {text}" for word, text in found)


def draw_table(heads, lines):
    bar = r"\|"  # in a cell, as GitHub Flavored Markdown asks
    return "\n".join(
        f"| {' | '.join(str(cell).replace('|', bar) for cell in line)} |"
        for line in (heads, ["---"] * len(heads), *lines)
    )


def say_range(values):
    first, *others = sorted(set(values))
    return f"{first} to {others[-1]}" if others else str(first)


def say_names(names):
    *others, last = sorted({f"`{name}`" for name in names})
    return f"{', '.join(others)} and {last}" if others else last


def day_of(run):
    return datetime.fromisoformat(run["started_at"]).astimezone(UTC).date()


def maker_of(model):
    """The first part of developer/model."""
    return model.partition("/")[0]
