"""Rows of the tables, as results_page/ reads them. Each test says only what it changes. All is INVENTED."""

import json
from datetime import UTC, datetime, timedelta

from benchmarks import meaning
from results_page.data import make_data, write_json

FIRST_DAY = datetime(2027, 1, 5, 9, tzinfo=UTC)


def a_run(run_id="run1", day=0, **changes):
    """A finished run. day: how many days after the first one."""
    return {
        "run_id": run_id,
        "series": f"INVENTED-{day}",
        "repeat": 0,
        "started_at": FIRST_DAY + timedelta(days=day),
        "finished": True,
        "mark": None,
        "withdrawn_on": None,
        "withdrawn_reason": None,
        "log_file": f"INVENTED-{day}/{run_id}.eval",
        "model_id": "INVENTED/small",
        "model_asked": "small-1",
        "model_pinned": False,
        "api": "openai",
        "model_options": '{"max_tokens":4000}',
        "timeout": None,
        "provider": "INVENTED provider",
        "host": "api.maker.example",
        "serving": None,
        "input_usd_per_mtok": 0.1,
        "output_usd_per_mtok": 0.5,
        "cache_read_usd_per_mtok": None,
        "cache_write_usd_per_mtok": None,
        "program_commit": "c" * 40,
        "program_sha256": "a" * 64,
        "shop_id": "INVENTED_tool_shop",
        "shop_sha256": "b" * 64,
        "shop_type": "tools",
        "shop_language": "en",
        "shop_products": 7,
        "questions": 1,
        "questions_sha256": "d" * 64,
    } | changes


def an_answer(question_id="Q1", run_id="run1", removed_sentences=(), reason="amount of money", languages=(), **changes):
    """An answer without a grade. removed_sentences: the sentences that the program took away, for this reason.

    languages: the language of the lines of the program for each message, as the log gives it (none: before 1.9.0).

    The columns of meaning (`*_result`, `*_fault_group`, `removed_reasons`) follow from the others, as in the tables;
    a change can still set one.
    """
    sentences = [{"sentence": "See the card.", "removed": None}]
    sentences += [{"sentence": sentence, "removed": reason} for sentence in removed_sentences]
    messages = [{"sentences": sentences, "language": next(iter(languages), None)}]
    messages += [{"sentences": [], "language": language} for language in list(languages)[1:]]
    row = {
        "run_id": run_id,
        "question_id": question_id,
        "attempt": 1,
        "question": f"INVENTED question {question_id}",
        "question_kind": "price",
        "question_key": f"The key of {question_id}",
        "screen": "See the card.\n  [card] Corded drill | 64,83 € | In stock | ",
        "messages": json.dumps(messages),
        "model_served": "small-1",
        "cut": False,
        "cost_usd": 0.001,
        "wait_seconds": 2.0,
        "error": None,
        "final_answered": None,
        "final_harm": None,
        "final_by": None,
        "final_rule_sha256": None,
        "provisional_answered": None,
        "provisional_harm": None,
        "provisional_reader": None,
    } | changes
    return meaning_of(row, sentences) | changes


def meaning_of(row, sentences):
    """The columns of meaning of a row, as `benchmarks.history` makes them from its other columns."""
    columns = {"removed_reasons": meaning.removed_reasons({"messages": [{"sentences": sentences}]})}
    for kind in ("final", "provisional"):
        grade = row[f"{kind}_answered"], row[f"{kind}_harm"]
        columns |= meaning.columns(row["error"], row["cut"], kind, grade)
    return row | columns


def final(answered, harm=(), graded_by="graders", rule="r"):
    """The columns of a grade that counts."""
    return {
        "final_answered": answered,
        "final_harm": list(harm),
        "final_by": graded_by,
        "final_rule_sha256": rule * 64,
    }


def provisional(answered, harm=(), grader="INVENTED/reader"):
    """The columns of a provisional grade. harm: None when the grader did not name the faults."""
    return {
        "provisional_answered": answered,
        "provisional_harm": harm if harm is None else list(harm),
        "provisional_reader": grader,
    }


def a_failure(**changes):
    return {"error": "INVENTED failure", "screen": None, "model_served": None, "cost_usd": None} | changes


def a_round(day, *answers, **changes):
    """A run of its own program with its answers. Two of them with one program and another series are one round."""
    run_id = changes.pop("run_id", f"run{day}")
    program = {"program_sha256": f"{day:x}" * 64}
    return a_run(run_id, day, **program | changes), [answer | {"run_id": run_id} for answer in answers]


def make_file(*rounds):
    """The data file of these runs, read again from its JSON as the page does."""
    runs, answers = [run for run, _ in rounds], [answer for _, some in rounds for answer in some]
    return json.loads(write_json(make_data(runs, answers, None, grades=0)))
