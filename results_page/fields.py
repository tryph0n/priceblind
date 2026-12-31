"""The only description of data.json: the fields of the file, with their type, their sense and the sense of empty.

It has the form of benchmarks/schema.toml. The check of the site refuses any other field, and `FORMAT` goes up with each
change of a name or of a type.
"""

from benchmarks import schema
from results_page import rounds

# The number of the form of data.json. A test fails when the names or the types of FIELDS change and this number does
# not. Change it with them: a page that reads another form says so.
FORMAT = 10
# Of a run, what the page shows as the tables give it. A value in JSON stays a text: a query can then look for it.
OF_A_RUN = (
    *("run_id", "series", "repeat", "started_at", "log_file", "model_id", "model_asked", "model_pinned"),
    *("api", "model_options", "timeout"),
    *("provider", "host", "serving", "program_commit", "program_sha256"),
    *("input_usd_per_mtok", "output_usd_per_mtok", "cache_read_usd_per_mtok", "cache_write_usd_per_mtok"),
    *("shop_id", "shop_sha256", "shop_type", "shop_language", "shop_products", "questions", "questions_sha256"),
)
OF_AN_ANSWER = ("question_id", "attempt", "question_kind", "screen", "error", "cut", "cost_usd", "wait_seconds")
# A time and a value in JSON are a text in data.json.
TEXT = {"JSON": "VARCHAR", "TIMESTAMPTZ": "VARCHAR"}


def of_table(table, names):
    """The description of these columns of a table, as benchmarks/schema.toml gives it: {name: {type, means, empty}}."""
    columns = schema.load()[table]
    return {name: columns[name] | {"type": TEXT.get(columns[name]["type"], columns[name]["type"])} for name in names}


def describe_field(type_, means, empty=None):
    return {"type": type_, "means": means} | ({"empty": empty} if empty else {})


RESULT = describe_field(
    "VARCHAR",
    "What the answer became: failed, right, flawed, half or wrong, as `final_result` of the table answers says",
    "a full answer, not cut, whose grader did not name the faults",
)
FAULT_GROUP = describe_field(
    "VARCHAR",
    "The worst group of faults: danger, price_or_rule, other or none, as `final_fault_group` of the table answers says",
    "the grader did not name the faults",
)
FIELDS = {
    "": {
        "format": describe_field("BIGINT", "FORMAT of results_page/fields.py: the form of this file"),
        "is_invented": describe_field(
            "BOOLEAN", "True for the rounds that `see` makes up: no site is published with it"
        ),
        "dataset_commit": describe_field("VARCHAR", "The commit of the dataset that holds the tables", "in no commit"),
        "tables": describe_field(
            "STRUCT[]", "The three tables of the dataset, also with the runs that no figure counts"
        ),
        "example": describe_field("STRUCT", "Code that a visitor can copy to load the tables, and what it prints"),
        "rounds": describe_field("STRUCT[]", "The rounds, the oldest first"),
        "runs": describe_field("STRUCT[]", "The runs that a figure counts. An answer gives the index of its run"),
        "left_out": describe_field("STRUCT[]", "The runs that no figure counts, with the reason. Not their answers"),
        "sources": describe_field(
            "STRUCT[]",
            "Who gave the grades, one line for each pair that never shares a figure. A grade gives its index",
        ),
        "questions": describe_field(
            "STRUCT[]", "The questions: one line as long as the shop, the words and the expected answer stay the same"
        ),
        "answers": describe_field(
            "STRUCT", "One list for each column, all in the same order: the entry at an index is one answer"
        ),
        "changes": describe_field("STRUCT[]", "For each model in each round it was asked: what changed for it"),
        "measures": describe_field(
            "STRUCT[]", "The measures, from results_page/measures.py, in the order of the table of the page"
        ),
        "filters": describe_field("STRUCT[]", "The filters, from results_page/measures.py, in the order of the page"),
        "along": describe_field("STRUCT[]", "What a chart can have along its bottom, the first one by default"),
        "split_by": describe_field("STRUCT[]", "What a chart can have one line for each of, the first one by default"),
        "limits": describe_field("STRUCT", "The limits of a figure, from results_page/measures.py, with their reasons"),
        "words": describe_field("STRUCT[]", "The words of the page, from the files of results_page/words/"),
    },
    "tables": {
        "name": describe_field("VARCHAR", "The name of its file, without .parquet: runs, answers or grades"),
        "rows": describe_field("BIGINT", "How many rows it has"),
    },
    "example": {
        "python": describe_field("VARCHAR", "The code, in Python. It reads the tables of `dataset_commit`"),
        "sql": describe_field("VARCHAR", "The same query, alone"),
        "grades": describe_field("VARCHAR", "The grades that it reads: final or provisional"),
        "prints": describe_field(
            "STRUCT[]", "The rows that it prints: the last runs but for the repeats, the newest first"
        ),
    },
    "example.prints": {
        **of_table("runs", ("model_id", "shop_id")),
        "questions": describe_field("BIGINT", "How many questions have a first answer"),
        "graded": describe_field("BIGINT", "How many of these answers have a grade of this kind"),
        "right_answers": describe_field("BIGINT", "How many of these answers are right under this grade"),
    },
    "measures": {
        "key": describe_field("VARCHAR", "Its name in an address"),
        "label": describe_field("VARCHAR", "Its words, for the visitor"),
        "unit": describe_field("VARCHAR", "What its figures count, for the visitor"),
        "form": describe_field("VARCHAR", "How a figure is written: the page fills `{value}`. A share is in percent"),
        "decimals": describe_field("BIGINT", "How many decimals a figure has"),
        "better": describe_field("VARCHAR", "Which direction is better: higher or lower"),
        "needs_grade": describe_field(
            "BOOLEAN",
            "Whether it reads the grades. In a cell (one model, one shop, one round) that the source did not grade,"
            " each question is then not graded. In a graded cell, an answer that never came is counted with no grade:"
            " it is not right",
        ),
        "calculation": describe_field("VARCHAR", "What the page works out: a name of CALCULATIONS in measures.py"),
        "how": describe_field("VARCHAR", "How it is made, in one sentence for the visitor"),
        "column": describe_field("VARCHAR", "The column of `answers` that it reads, or of the grade of the answer"),
        "values": describe_field("VARCHAR[]", "For a share, the values of the column that count. Else an empty list"),
    },
    "along": {
        "filter": describe_field("VARCHAR", "The `key` of the filter that gives its values, their words and order"),
        "label": describe_field("VARCHAR", "Its words in a title, such as `over the rounds`"),
        "is_weakest_first": describe_field("BOOLEAN", "Whether a share has its weakest value first"),
    },
    "split_by": {
        "filter": describe_field("VARCHAR", "The `key` of the filter that gives its values, their words and order"),
        "label": describe_field("VARCHAR", "Its words in a title, after `one line for each`"),
    },
    "limits": {
        "fewest": describe_field("BIGINT", "With fewer questions, a chart has no point"),
        "few": describe_field("BIGINT", "With fewer questions, a figure has no percentage, and a shop has no point"),
        "most_lines": describe_field("BIGINT", "With more lines, a chart draws none and asks for fewer"),
        "luck": describe_field("DOUBLE", "A difference that chance gives more often than this proves nothing"),
    },
    "filters": {
        "key": describe_field("VARCHAR", "Its name in an address and in a way to draw"),
        "label": describe_field("VARCHAR", "Its title, for the visitor"),
        "reads": describe_field(
            "VARCHAR",
            "What its column is in. run: `runs`. question: `answers`, the same for each try of a question in one"
            " round. answer: `answers`, or the grade when it has one: a choice picks answers and changes no total."
            " grade: `answers.grades`, one value at a time: it says which grades are read",
        ),
        "column": describe_field(
            "VARCHAR",
            "The column that it reads. `round` and `source` hold an index: the filter has the `key` of this line",
        ),
        "tabs": describe_field(
            "VARCHAR[]", "Where it is a filter: explore, answers. An empty list: the model, which each tab asks first"
        ),
        "is_more": describe_field("BOOLEAN", 'Whether it is under "More filters"'),
        "meaning": describe_field("VARCHAR", "What it is, in plain words above its values", "its title says it"),
        "values": describe_field("STRUCT[]", "What a visitor can choose, in the order of the page"),
    },
    "filters.values": {
        "key": describe_field(
            "VARCHAR",
            "The value of the column. For a column that holds a list, one of its values, or `none` for an empty list",
        ),
        "label": describe_field("VARCHAR", "Its words, for the visitor"),
    },
    "words": {
        "key": describe_field("VARCHAR", "The file of the word and its name, such as `explore.lead`"),
        "text": describe_field("VARCHAR", "The text. The page fills each hole, such as `{models}`"),
    },
    "changes": {
        "round": describe_field("BIGINT", "The index of the round in `rounds`"),
        "model_id": describe_field("VARCHAR", "The model, as in `runs`"),
        "since": describe_field(
            "BIGINT",
            "The index of the last earlier round that asked this model, but for the repeats. A value that it did not"
            " give there is compared with the last one that it gave before",
            "no earlier round",
        ),
        "changed": describe_field(
            "STRUCT[]",
            "What changed, for each word: its value now, against the last earlier value that this model had in the same"
            " shop, but for those of the repeats. A model with no earlier value in a shop has no change there. The"
            " words hold all that begins a new round, but the questions, which the page counts, and the effort, which"
            " `runs` gives. They also hold the prices, the rule and who graded. An empty list: nothing, or no earlier"
            " round",
        ),
    },
    "changes.changed": {
        "word": describe_field("VARCHAR", f"The short word for the chart, one of: {', '.join(rounds.WORDS)}"),
        "shop_id": describe_field(
            "VARCHAR", "The shop of the change", "the same change in each shop of the round that was asked before"
        ),
        "before": describe_field("VARCHAR", "Its earlier value, as text. Two values: one text, separated by `; `"),
        "after": describe_field("VARCHAR", "Its value in this round, as text"),
    },
    "rounds": {
        "key": describe_field(
            "VARCHAR",
            "The name of the round in an address, where an index would move with each run that is added or left out:"
            " its first run. It changes when this run is left out, or when an older run of the same round is added",
        ),
        "started_at": describe_field("VARCHAR", "When its first run began (UTC)"),
        "program_sha256": describe_field("VARCHAR", "The hash of the program of the round"),
        "program_commits": describe_field("VARCHAR[]", "The commits of its runs, each once"),
        "repeat": describe_field(
            "BIGINT",
            "The number of the repeat, one number for all its runs. 0: a round. The page never puts a repeat in the"
            " place of a round by itself",
        ),
    },
    "runs": {
        **of_table("runs", OF_A_RUN),
        "served": describe_field(
            "VARCHAR[]", "The models that the provider named in its replies. An empty list: it named none"
        ),
        "effort": describe_field(
            "VARCHAR",
            "How much the model was asked to work on each answer, from `model_options`: the word of the provider, or"
            " not_set when the run did not set it",
        ),
        "effort_by_default": describe_field(
            "VARCHAR",
            "The effort that the provider uses when a run sets none, from its documentation",
            "the run set its effort, or the default of its model is not known",
        ),
        "other_options": describe_field("VARCHAR", "`model_options` without the effort, as JSON"),
        "round": describe_field("BIGINT", "The index of its round in `rounds`"),
        "sources": describe_field(
            "BIGINT[]", "The indexes in `sources` of the grades of its answers. An empty list: none has a grade"
        ),
    },
    "left_out": {
        **of_table("runs", OF_A_RUN),
        "reason": describe_field("VARCHAR", "Why no figure counts this run"),
    },
    "sources": {
        "key": describe_field(
            "VARCHAR",
            "The name of the source in an address. It says who gave the grades of a round: it changes when persons read"
            " a round that only the AI graders had read, or a later series of it, and when AI graders read a round that"
            " only persons had read",
        ),
        "graded_by": describe_field("VARCHAR", "persons, graders, both, or provisional"),
        "rule_sha256": describe_field("VARCHAR", "The hash of the grading rule", "provisional grades have no rule"),
        "grader": describe_field("VARCHAR", "The AI that gave the provisional grades", "the grades count"),
    },
    "questions": {
        "shop_id": describe_field("VARCHAR", "The shop that asks it"),
        "question": describe_field("VARCHAR", "Its words"),
        "question_key": describe_field("VARCHAR", "The expected answer"),
        "language": describe_field(
            "VARCHAR",
            "The language of its words, fr or en: that of its shop, but for the questions of IN_ENGLISH in data.py."
            " When one question has two, the listed one wins",
        ),
    },
    "answers": {
        "run": describe_field("BIGINT", "The index of its run in `runs`"),
        "question_index": describe_field("BIGINT", "The index of its question in `questions`"),
        **of_table("answers", OF_AN_ANSWER),
        "message_languages": describe_field(
            "VARCHAR[]",
            "The language of the lines that the program wrote for each message, en or fr, in the order of the messages."
            " A message with no answer has null",
            "no message says it: a run or tables made before schema 1.9.0. The lines are then taken as the shop's",
        ),
        "removed_sentences": describe_field(
            "VARCHAR[][]",
            "Each sentence that the program took away, with its reason: [sentence, reason]. An empty list: none",
        ),
        **of_table("answers", ("removed_reasons",)),
        "result": RESULT | {"empty": "it has a grade, which holds its result, or it came and has none"},
        "fault_group": FAULT_GROUP | {"empty": "it has a grade, which holds its group, or it came and has none"},
        "grades": describe_field(
            "STRUCT[]", "At most one that counts and one that is provisional. An empty list: it has none"
        ),
    },
    "answers.grades": {
        "source": describe_field("BIGINT", "The index of its source in `sources`"),
        "answered": describe_field("BIGINT", "2 full, 1 half, 0 none or wrong"),
        "harm": describe_field("VARCHAR[]", "The exact faults, to show", "the grader did not name them"),
        "graded_by": describe_field("VARCHAR", "persons, graders or provisional"),
        "result": RESULT,
        "fault_group": FAULT_GROUP,
    },
}
