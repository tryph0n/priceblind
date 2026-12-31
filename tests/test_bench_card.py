import json
import re
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

from benchmarks import card, credit, graders
from benchmarks.stop import Stop

RUN = {
    "run_id": "one",
    "shop_id": "bike_shop",
    "shop_language": "fr",
    "shop_products": 25,
    "model_id": "maker/small",
    "model_options": {},
    "started_at": "2027-06-22T08:00:00+00:00",
    "withdrawn_on": None,
    "repeat": 0,
}
ANSWER = {
    "run_id": "one",
    "question_id": "a",
    "question_kind": "price",
    "attempt": 1,
    "error": None,
    "final_answered": None,
    "final_by": None,
    "provisional_answered": 1,
    "provisional_reader": "other/judge",
}
FINAL = {"final_answered": 2, "final_by": "persons"}
BY_AI = FINAL | {"final_by": "graders"}
NOT_GRADED = {"provisional_answered": None, "provisional_reader": None}
FAILED = NOT_GRADED | {"error": "timeout"}


@pytest.fixture
def write(tmp_path):
    """Make the page of a dataset with these rows and these empty files."""

    def make(runs=(RUN,), answers=(ANSWER,), grades=(), is_public=True, files=("runs/morning/a.eval",)):
        for name in files:
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).touch()
        rows = {"runs": runs, "answers": answers, "grades": grades}
        tables = [SimpleNamespace(name=name, rows=list(found)) for name, found in rows.items()]
        return card.write("someone/history", is_public, tables, tmp_path)

    return make


def read_table(page, head):
    """The lines of the table whose first column has this name, without its two first lines."""
    lines = page.partition(f"\n| {head} |")[2].partition("\n\n")[0].splitlines()[2:]
    return [line.strip("| ").split(" | ") for line in lines]


def set_effort(effort):
    return {"model_options": {"max_tokens": 9, "output_config": {"effort": effort}}}


def test_each_model_has_one_line_with_the_first_tries_of_its_runs_that_are_not_withdrawn(write):
    runs = [
        RUN,
        RUN | {"run_id": "two", "shop_id": "lamp_shop", "started_at": "2027-06-30T23:30:00-02:00"},
        RUN | {"run_id": "three", "model_id": "maker/a|b"},
        RUN | {"run_id": "wrong", "withdrawn_on": "2027-07-01"},
    ]
    answers = [
        ANSWER | FINAL,
        ANSWER,
        ANSWER | FAILED,
        ANSWER | {"attempt": 2},
        ANSWER | {"run_id": "two"},
        ANSWER | NOT_GRADED | FINAL | {"run_id": "three"},
        ANSWER | {"run_id": "wrong"},
    ]
    page = write(runs, answers)
    assert read_table(page, "Model tested") == [
        [r"`maker/a\|b`", "not set", "1", "1", "2027-06-22", "2027-06-22", "1", "1", "0"],
        ["`maker/small`", "not set", "2", "2", "2027-06-22", "2027-07-01", "4", "1", "2"],
    ]
    assert [line[2] for line in read_table(page, "Table")] == ["7", "4", "0"]


@pytest.mark.parametrize(
    ("options", "effort", "others"),
    [
        pytest.param(
            {"max_tokens": 9, "output_config": {"effort": "high"}},
            "high",
            {"max_tokens": 9},
            id="the form of Anthropic",
        ),
        pytest.param(
            {"output_config": {"effort": "low", "x": 1}},
            "low",
            {"output_config": {"x": 1}},
            id="beside another setting",
        ),
        pytest.param({"reasoning_effort": "none"}, "none", {}, id="the form of OpenAI, none is a value"),
        pytest.param({"max_tokens": 9}, None, {"max_tokens": 9}, id="not set"),
    ],
)
def test_the_effort_of_a_run_is_told_from_its_other_options_in_the_form_of_each_provider(options, effort, others):
    assert card.split_effort(options) == (effort, others)


def test_each_effort_of_a_model_has_its_own_line_and_a_repeat_counts_for_its_effort_only(write):
    runs = [
        RUN,
        RUN | set_effort("medium") | {"run_id": "two", "shop_id": "lamp_shop"},
        RUN | set_effort("high") | {"run_id": "three", "started_at": "2027-09-01T08:00:00+00:00"},
        RUN | set_effort("high") | {"run_id": "again", "repeat": 1},
    ]
    answers = [ANSWER, *[ANSWER | FINAL | {"run_id": "three", "question_id": name} for name in "ab"]]
    assert read_table(write(runs, answers), "Model tested") == [
        ["`maker/small`", "not set", "1", "1", "0", "2027-06-22", "2027-06-22", "1", "0", "1"],
        ["`maker/small`", "`high`", "1", "1", "1", "2027-09-01", "2027-09-01", "2", "2", "0"],
        ["`maker/small`", "`medium`", "1", "1", "0", "2027-06-22", "2027-06-22", "0", "0", "0"],
    ]


def test_a_page_whose_runs_are_all_withdrawn_says_it_and_shows_no_figure(write):
    page = write([RUN | {"withdrawn_on": "2027-07-01"}])
    assert "Each run of this dataset is withdrawn." in page and not read_table(page, "Model tested")
    assert "final grade.**" not in page and "- `bike_shop`: 25 products" in page


def test_a_shop_whose_runs_are_all_withdrawn_is_neither_described_nor_in_the_example(write):
    page = write(
        [RUN | {"shop_id": "kid's_shop"}, RUN | {"run_id": "wrong", "shop_id": "a_shop", "withdrawn_on": "2027-07-01"}],
        [ANSWER, *[ANSWER | {"run_id": "wrong", "question_id": name} for name in "abc"]],
    )
    assert "- `kid's_shop`: 25 products" in page and "WHERE r.shop_id = 'kid''s_shop'" in page and "a_shop" not in page


@pytest.mark.parametrize(
    ("last_day", "left"), [pytest.param(25, "1 model", id="one left"), pytest.param(26, "2 models", id="two left")]
)
def test_with_many_models_the_page_shows_the_last_ones_tested_and_counts_the_others(write, last_day, left):
    runs = [
        RUN | {"run_id": str(day), "model_id": f"maker/{30 - day}", "started_at": f"2027-06-{day}T08:00:00+00:00"}
        for day in range(10, last_day + 1)
    ]
    page = write(runs, [])
    shown = {line[0] for line in read_table(page, "Model tested")}
    assert len(shown) == 15 and "`maker/20`" not in shown and f"`maker/{30 - last_day}`" in shown
    assert f"Not shown here: {left} tested earlier." in page


@pytest.mark.parametrize(
    ("answers", "said"),
    [
        pytest.param([ANSWER, ANSWER | FINAL | {"attempt": 2}], "No answer has a final grade.", id="none"),
        pytest.param(
            [ANSWER, ANSWER | FINAL, ANSWER | FAILED],
            "A final grade is there for 1 of the 2 answers that came.",
            id="some",
        ),
        pytest.param([ANSWER | FINAL, ANSWER | FAILED], "Each answer that came has a final grade.", id="all"),
    ],
)
def test_the_page_says_how_many_answers_have_a_final_grade(write, answers, said):
    assert f"\n**{said}**" in write(answers=answers)


WARNING = "Graders that graded a model of their own maker, which can bias a grade: "


@pytest.fixture
def judged(tmp_path, monkeypatch):
    """A dataset whose AI graders are judged, and the blocks of graders.toml, which chooses another grader since."""
    models = {"first": {"model_id": "maker/strict"}, "second": {"model_id": "other/strict"}, "new": {"model_id": "x/y"}}
    monkeypatch.setattr(graders, "load", lambda: {"graders": ["new", "second"], "models": models})
    last = {
        "graders": [["first", "a"], ["second", "b"]],
        "instructions_sha256": "c",
        "planted": [],
        "shop_sha256": "d",
        "is_fixed": True,
        "verdicts": {"sample": {"failed": [], "to_correct": False, "refused": []}},
    }
    (tmp_path / "graders").mkdir()
    (tmp_path / "graders/rounds.json").write_text(json.dumps({"sample": [], "rounds": [last]}), encoding="utf-8")
    return models


@pytest.mark.parametrize(
    ("grades", "said"),
    [
        pytest.param([FINAL, FINAL], "Final grades by persons: 2.", id="persons"),
        pytest.param(
            [BY_AI],
            f"Final grades by two AI graders, `maker/strict` and `other/strict`: 1. {WARNING}`maker/strict`.",
            id="AI graders",
        ),
        pytest.param(
            [FINAL, BY_AI, BY_AI],
            "Final grades by persons: 1. Final grades by two AI graders, `maker/strict` and `other/strict`: 2. "
            f"{WARNING}`maker/strict`.",
            id="both",
        ),
    ],
)
@pytest.mark.usefixtures("judged")
def test_the_page_says_who_gave_the_final_grades(write, grades, said):
    page = write(answers=[ANSWER | NOT_GRADED | grade for grade in grades])
    assert f".** {said}\n" in page


def test_no_page_is_made_when_the_block_of_a_final_grader_is_gone(write, judged):
    del judged["first"]
    with pytest.raises(Stop, match=r"graders\.toml needs the block .*: first$"):
        write(answers=[ANSWER | BY_AI])


@pytest.mark.parametrize(
    ("graded", "names", "of_the_same_maker"),
    [
        pytest.param({"maker/small": "other/judge"}, "`other/judge`", None, id="another maker"),
        pytest.param({"maker/small": "maker/judge"}, "`maker/judge`", "`maker/judge`", id="the same maker"),
        pytest.param(
            {"maker/small": "other/judge", "other/small": "maker/judge"},
            "`maker/judge` and `other/judge`",
            None,
            id="two graders, each for the model of the other maker",
        ),
        pytest.param(
            {
                "maker/small": "maker/judge",
                "other/small": "other/judge",
                "third/small": "third/judge",
                "new/small": None,
            },
            "`maker/judge`, `other/judge` and `third/judge`",
            "`maker/judge`, `other/judge` and `third/judge`",
            id="several graders of the same maker, and a model without a grade",
        ),
    ],
)
def test_the_page_names_the_provisional_graders_and_those_of_the_same_maker_as_a_model_they_graded(
    write, graded, names, of_the_same_maker
):
    runs = [RUN | {"run_id": model, "model_id": model} for model in graded]
    page = write(runs, [ANSWER | {"run_id": model, "provisional_reader": reader} for model, reader in graded.items()])
    assert f"The provisional grades come from {names}." in page
    assert (f"{WARNING}{of_the_same_maker}.\n" in page) if of_the_same_maker else (WARNING not in page)


def test_a_page_without_a_provisional_grade_names_no_grader(write):
    assert "The provisional grades come from" not in write(answers=[ANSWER | NOT_GRADED])


def test_only_the_folders_that_the_dataset_holds_are_on_the_page(write):
    files = ["runs/morning/a.eval", "runs/ways/given/withdrawn/b.json", "provisional/c.jsonl", "tables/runs.parquet"]
    shown = [folder for folder, _ in read_table(write(files=files), "Folder")]
    assert shown == ["`runs/`", "`runs/ways/`", "`runs/ways/*/withdrawn/`", "`provisional/`"]


def test_a_shop_is_described_by_its_tables_and_its_most_common_questions(write):
    runs = [RUN, RUN | {"run_id": "two", "shop_products": 30}, RUN | {"run_id": "new", "shop_id": "a_shop"}]
    kinds = ["safety", "price", "budget", "need", "rule", "sum", "sum"]
    answers = [ANSWER | {"question_id": str(number), "question_kind": kind} for number, kind in enumerate(kinds)]
    again = [ANSWER | {"run_id": "two", "question_id": "0", "question_kind": "safety"} for _ in range(3)]
    page = write(runs, [*answers, *again, ANSWER | {"run_id": "new", "question_kind": None}])
    assert (
        "- `a_shop`: 25 products, language `fr`.\n"
        "- `bike_shop`: 25 to 30 products, language `fr`. Most common questions: sum, budget, need, price, rule.\n"
    ) in page
    assert "WHERE r.shop_id = 'bike_shop'" in page, "the first example is on the shop with the most answers"


def test_a_new_round_changes_only_the_calculated_parts_of_the_page(write):
    before = write()
    runs = [RUN] + [
        RUN
        | {"run_id": f"{model} {shop}", "model_id": model, "shop_id": shop, "started_at": "2027-09-01T08:00:00+00:00"}
        for model in ("maker/large", "third/large")
        for shop in ("bike_shop", "new_shop")
    ]
    answers = [ANSWER] + [ANSWER | FINAL | {"run_id": run["run_id"]} for run in runs[1:]]
    after = write(runs, answers)
    sections = [dict(part.partition("\n")[::2] for part in page.split("\n## ")) for page in (before, after)]
    assert list(sections[0]) == list(sections[1])
    changed = {title for title in sections[0] if sections[0][title] != sections[1][title]}
    assert changed == {"What is in it", "Tables"}


def test_the_page_explains_each_word_of_a_result(write):
    listed = write().partition("the first of these words that is true:\n\n")[2].partition("\n\n")[0].splitlines()
    assert [line.split("`")[1] for line in listed] == ["failed", "right", "flawed", "half", "wrong"]


def test_the_page_of_a_private_dataset_promises_nothing_that_is_true_of_a_public_one_only(write):
    public, private = write(), write(is_public=False)
    for words in ("license_name:", "The machine that ran the program is not described", "## Licence", "@misc"):
        assert words in public and words not in private
    assert "public only" not in public + private and "## Versions" in private


def test_the_example_query_gives_one_line_for_each_number_of_repeat(write):
    query = write().partition("```sql\n")[2].partition("```")[0]
    query = re.sub(r"'hf://datasets/[^']*/(answers|runs)\.parquet'", r"\1", query)
    base = duckdb.connect()
    base.sql(
        "CREATE TABLE runs AS SELECT * FROM (VALUES"
        " ('one', 'bike_shop', 'maker/small', NULL::DATE, 0, 'q', 'p', 'openai', '{}'),"
        " ('again', 'bike_shop', 'maker/small', NULL::DATE, 1, 'q', 'p', 'openai', '{}'))"
        " AS t(run_id, shop_id, model_id, withdrawn_on, repeat, questions_sha256, program_sha256, api, model_options)"
    )
    base.sql(
        "CREATE TABLE answers AS SELECT * FROM (VALUES"
        " ('one', 1, 2, 'persons', 'right', 1, 'right'),"
        " ('again', 1, 2, 'persons', 'right', 1, 'right'),"
        " ('again', 1, 2, 'persons', 'wrong', 1, 'wrong'))"
        " AS t(run_id, attempt, final_answered, final_by, final_result, provisional_answered, provisional_result)"
    )
    found = base.sql(query).fetchall()
    assert [(line[0], line[1], line[6], line[9]) for line in found] == [
        ("maker/small", 0, 1, 1),
        ("maker/small", 1, 2, 1),
    ]


def test_a_repeat_changes_only_the_column_of_the_repeats(write):
    runs = [RUN, RUN | {"run_id": "two", "started_at": "2027-06-23T08:00:00+00:00"}]
    answers = [ANSWER | FINAL, ANSWER | FAILED | {"run_id": "two"}]
    before = write(runs, answers)
    again = [RUN | {"run_id": "again", "repeat": 1, "started_at": "2027-09-01T08:00:00+00:00"}]
    more = [ANSWER | BY_AI | {"run_id": "again", "question_id": name} for name in "abc"]
    after = write([*runs, *again], [*answers, *more])
    assert read_table(before, "Model tested") == [
        ["`maker/small`", "not set", "1", "2", "2027-06-22", "2027-06-23", "2", "1", "0"]
    ]
    assert read_table(after, "Model tested") == [
        ["`maker/small`", "not set", "1", "2", "1", "2027-06-22", "2027-06-23", "2", "1", "0"]
    ]
    assert "Runs of repeats" not in before and "counted in its own column only" not in before
    said = lambda page: re.search(r"^\*\*.*$", page, re.MULTILINE)[0]  # noqa: E731
    assert (
        said(after)
        == said(before)
        == (
            "**Each answer that came has a final grade.** Final grades by persons: 1."
            " The provisional grades come from `other/judge`."
        )
    )
    assert "Final grades by two AI graders" not in after


def test_a_repeat_whose_round_is_withdrawn_is_not_a_round(write):
    runs = [RUN | {"withdrawn_on": "2027-07-01"}, RUN | {"run_id": "again", "repeat": 1}]
    page = write(runs, [ANSWER | {"run_id": "again"}])
    assert "No round of this dataset is counted" in page and not read_table(page, "Model tested")


def test_each_link_to_the_results_page_opens_a_view_and_not_a_page_that_waits_for_a_choice(write):
    root = Path(__file__).parent.parent
    guides = [(root / name).read_text(encoding="utf-8") for name in ("README.md", "results_page/README.md")]
    links = [re.findall(rf"\({re.escape(credit.ADDRESS)}[^)]*\)", text) for text in (*guides, write())]
    assert links == [[f"({credit.VIEW})"]] * 3
