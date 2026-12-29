"""The only module that knows Inspect AI: it runs the questions of a test, and gives a log back as plain rows.

A run is one model in one shop, each question asked once: one log file in the folder of its series.
"""

import asyncio
import hashlib
import io
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from inspect_ai import Task, eval_set
from inspect_ai.dataset import Sample
from inspect_ai.log import read_eval_log, write_eval_log
from inspect_ai.model import GenerateConfig, Model, ModelAPI, ModelOutput, modelapi

from benchmarks import models, schema
from benchmarks.stop import Stop, write_whole

# Outside the repository: `git worktree remove` deletes the files that git ignores without a question.
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "priceblind"
RUNS = DATA / "runs"


@modelapi(name="priceblind")
class Program(ModelAPI):
    """For Inspect, the whole program is the model: a question goes in, the screen of the customer comes out."""

    def __init__(self, model_name, ask):
        super().__init__(model_name)
        self.ask, self.problem = ask, None

    async def generate(self, input, tools, tool_choice, config):
        try:
            record = await asyncio.to_thread(self.ask, input[-1].text)
        except Exception as problem:
            self.problem = problem
            raise
        output = ModelOutput.from_content(self.model_name, record["screen"], error=record["error"])
        output.metadata = record
        return output


def ask_all(folder, facts, questions, ask):
    """Ask the questions that this model has not answered yet in this shop, one at a time. Raise what stopped it.

    facts: what is known of the run, which Inspect keeps as it is.
    ask: gives the record of a question (recorder.py). A record is a finished answer, also when the model failed.
    """
    drop_copies(folder, facts)  # Inspect goes on from the newest, which can be the emptiest
    program = Program(facts["model"], ask)
    task = Task(
        name=facts["shop_id"],
        model=Model(program, GenerateConfig()),
        metadata=facts | {"schema_version": schema.load()["version"]},
        dataset=[
            Sample(
                id=line["id"],
                input=line["question"],
                target=line["key"],
                metadata={"kind": line.get("kind"), "facts": facts_of(line)},
            )
            for line in questions
        ],
    )
    finished, logs = eval_set(
        [task],
        log_dir=str(folder),
        log_dir_allow_dirty=True,  # the other models and shops of the series are there too
        max_tasks=1,
        max_samples=1,  # the wait of a customer is measured: no other question at the same time
        retry_attempts=0,
        retry_immediate=False,
        log_buffer=1,  # each answer is in the log before the next question: it is paid, and a terminal can be closed
        log_realtime=False,
        display="none",
        score=False,
    )
    if program.problem:
        raise program.problem
    if not finished:
        raise Stop(f"Inspect could not finish {facts['model']} in {facts['shop_id']}: {logs[0].error}")
    forget_this_machine(drop_copies(folder, facts))


def facts_of(line):
    """What a check without a reader needs."""
    return line.get("facts", {}) | ({"amounts": line["amounts"]} if "amounts" in line else {})


def drop_copies(folder, facts):
    """Keep one log of this model in this shop, the fullest. Give its path, or None when there is no log yet."""
    copies = read_copies(folder).get((facts["model"], facts["shop_id"]), [])
    paths = [folder.parent / run["log_file"] for run, _ in copies]
    for path in paths[:-1]:
        path.unlink()
    return paths[-1] if paths else None


def forget_this_machine(path):
    """Inspect keeps the traceback of each stop, with the folders of this machine, and the address of the repository.

    The whole log is written again: its journal repeats them. In one move, because these answers were paid. Its list of
    the logs repeats the address too, and nothing here reads it.
    """
    path.with_name("logs.json").unlink(missing_ok=True)
    log = read_eval_log(str(path))
    if not log.eval.revision and not any(sample.error_retries for sample in log.samples):
        return  # done by an earlier command: the file must not change, its hash is in the record
    log.eval.revision = None  # the whole commit is in the facts of the run
    for sample in log.samples:
        sample.error_retries = None
    write_whole(path, lambda draft: write_eval_log(log, str(draft), format="eval"))


def read_series(folder):
    """The runs of a series, each with its answers: [(run, answers), ...]."""
    return [copies[-1] for copies in read_copies(folder).values()]


def read_others(folder, given):
    """The runs of all the series of this folder, but for those of the folders that are given."""
    return [found for path in sorted(folder.glob("*/")) if path not in given for found in read_series(path)]


def without_copies(runs):
    """A copy of a series is not a second run: it has the same number. Say which one is left out.

    The fullest stays, because a copy can be older than the last answers. Of two that are the same, the series with the
    first name stays: `2027-01-morning` and not `2027-01-morning.bak`.
    """
    kept, names = {}, set()
    for run, answers in sorted(runs, key=lambda one: (-len(one[1]), not one[0]["finished"], one[0]["series"])):
        first, _ = kept.setdefault(run["run_id"], (run, answers))
        if first is not run:
            names.add((run["series"], first["series"]))
    for copy, series in sorted(names):
        print(f"{copy} holds copies of runs of {series}: they are left out")
    return sorted(kept.values(), key=lambda one: (one[0]["series"], one[0]["log_file"]))


def use_present_keys(runs, present):
    """A key that was corrected is for the old answers too: they are read again, not asked again. Give its questions."""
    corrected = set()
    for run, answers in runs:
        for answer in answers:
            line = present.get(run["shop_id"], {}).get(answer["question"])
            if line and line["key"] != answer["question_key"]:
                corrected.add(f"{run['shop_id']} {line['id']}")
            if line:
                answer |= {"question_key": line["key"], "question_facts": facts_of(line)}
    return sorted(corrected)


def read_copies(folder):
    """The logs of each model in each shop, the fullest last: {(model, shop): [(run, answers), ...]}.

    A killed command leaves its log. The next one copies its answers in a new log, then asks what is left.
    """
    found = {}
    for path in sorted(folder.glob("*.eval")):
        run, answers = read_run(path)
        found.setdefault((run["model"], run["shop_id"]), []).append((run, answers))
    return {pair: sorted(copies, key=lambda copy: len(copy[1])) for pair, copies in found.items()}


def read_run(path, content=None):
    """The plain rows of a log: the run, and its answers in the order of the questions.

    content: the bytes of the file, when they are read already. The rows and the hash are of the same bytes: a file can
    change between two readings.

    schema.toml says which names are columns of the tables of all the runs, and what they mean. Another name here goes
    there too, as a column or in `left_out`. `model` is the name of the block in models.toml. `limits` and
    `grading_rule_sha256` are as they were before the first question.

    `cost_usd` counts the calls that gave their numbers of tokens, and is None when none did. A provider may also bill
    an answer that came too late or cut, an error 500 or a web page: nobody knows these from here, so the bill on its
    site can be higher.
    """
    try:
        content = path.read_bytes() if content is None else content
        log = read_eval_log(io.BytesIO(content), resolve_attachments=True, format="eval")
    except Exception as error:  # a damaged file gives errors of many kinds
        raise Stop(
            f"{path} cannot be read ({type(error).__name__}). If no command is writing it now, move it out of the"
            " folder of the runs, then type the command of its series again: its questions are asked, and paid, again"
        ) from None
    facts = log.eval.metadata or {}
    if "schema_version" not in facts:
        raise Stop(f"{path} is not a log of benchmarks.run: move it out of the folder of the runs")
    schema.check_version(facts["schema_version"], path)
    order = {name: place for place, name in enumerate(log.eval.dataset.sample_ids)}
    samples = sorted((s for s in log.samples or [] if not s.error and s.output.metadata), key=lambda s: order[s.id])
    answers = [read_answer(log.eval.task_id, facts, sample) for sample in samples]
    calls = [call for answer in answers for call in answer["calls"]]
    # Inspect keeps the text of any error. Only that of a Stop is written for a reader, without a folder of the machine.
    stopped = [log.error.message] if log.error and log.error.message.startswith(Stop.__name__) else []
    if log.status == "started":
        stopped = [
            "its log has no end: the command was killed, or it still runs. The question in progress may have been paid,"
            " and it is in no answer"
        ]
    run = {
        **facts,
        "run_id": log.eval.task_id,
        "series": path.parent.name,
        "started_at": min((call["started_at"] for call in calls), default=log.eval.created),
        "finished_at": max(map(end, calls), default=log.eval.created),
        "inspect_version": log.eval.packages["inspect_ai"],
        "log_file": f"{path.parent.name}/{path.name}",
        "log_sha256": hashlib.sha256(content).hexdigest(),
        "questions": len(order),
        "finished": log.status == "success",
        "stops": facts["stops"] + stopped,
    }
    return run, answers


def mark(run):
    """Why nobody can find the code of this run again, or None. Such a run helps a trial, not a publication."""
    if not run["program_commit"]:
        return "this code is not in a commit"
    if run["changed_files"]:
        return f"files changed since the commit: {', '.join(run['changed_files'])}"
    return None


def read_answer(run_id, facts, sample):
    record = sample.output.metadata
    replies = [call["reply"] for call in record["calls"] if call["reply"]]
    counts = [tokens for reply in replies if (tokens := models.count_tokens(reply))]
    screen = record["screen"] or None
    return {
        "run_id": run_id,
        "question_id": sample.id,
        "turn": 1,
        "question": sample.input,
        "question_key": sample.target,
        "question_kind": sample.metadata["kind"],
        "question_facts": sample.metadata["facts"],
        "screen": screen,
        "screen_sha256": hash_screen(facts["shop_sha256"], sample.input, screen),
        "cards": [
            {"product_id": card["id"], "title": card["title"], "price": card["price"], "why": record["why"][card["id"]]}
            for card in (record["answer"] or {}).get("products", [])
        ],
        "removed": [
            {"sentence": sentence, "reason": reason}
            for sentence, reason in (record["answer"] or {}).get("checked", [])
            if reason
        ],
        "calls": [read_call(call) for call in record["calls"]],
        "searches": sum(map(count_searches, replies)),
        **{name: add(tokens[name] for tokens in counts) for name in models.TOKENS},
        "wait_seconds": record["wait_seconds"],
        "cost_usd": add(models.dollars_billed(facts, tokens) for tokens in counts),
        "error": record["error"],
    }


def read_call(call):
    tokens = (call["reply"] and models.count_tokens(call["reply"])) or {}
    return {
        **{name: call[name] for name in ("started_at", "seconds", "status", "error")},
        "is_safety_check": call.get("is_safety_check", False),  # a run can be older than this check
        "stop_reason": dig(call["reply"], "choices", 0, "finish_reason"),
        "model_served": served if isinstance(served := dig(call["reply"], "model"), str) else None,
        "input_tokens": tokens.get("input_tokens"),
        "output_tokens": tokens.get("output_tokens"),
    }


def count_searches(reply):
    asked = dig(reply, "choices", 0, "message", "tool_calls") or []
    return sum(dig(call, "function", "name") == "search_products" for call in asked)


def dig(value, *path):
    """A part of a raw reply, or None: a provider can send any form."""
    for step in path:
        try:
            value = value[step]
        except (LookupError, TypeError):
            return None
    return value


def add(counts):
    """None when no call says it: not to speak of a cache is not to have none, and an unknown cost is not a zero."""
    known = [count for count in counts if count is not None]
    return sum(known) if known else None


def end(call):
    after = datetime.fromisoformat(call["started_at"]) + timedelta(seconds=call["seconds"])
    return after.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def hash_screen(shop_sha256, *seen):
    """The link between an answer and its grades: the same shop, the same words read. seen: the question, the screen."""
    text = json.dumps([shop_sha256, *seen], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()
