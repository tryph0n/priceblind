"""Runs the questions of a test with Inspect AI, and gives a log back as plain rows.

The other modules of benchmarks/ see these rows, and nothing of Inspect. A run is one model in one shop, each question
asked once: one log file in the folder of its series. A question that the provider did not answer is asked again at the
next start, and the log keeps each try.
"""

import asyncio
import hashlib
import io
import json
import os
import struct
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from inspect_ai import Task, eval_set
from inspect_ai.dataset import Sample
from inspect_ai.log import read_eval_log, write_eval_log
from inspect_ai.model import ChatMessageUser, GenerateConfig, Model, ModelAPI, ModelOutput, modelapi

from benchmarks import models, schema, shops, ways
from benchmarks.recorder import is_unanswered
from benchmarks.stop import Stop, write_whole
from priceblind import advice

# Outside the repository: `git worktree remove` deletes the files that git ignores without a question.
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "priceblind"
RUNS = DATA / "runs"
# The hour, then the day, as a ZIP archive writes them (APPNOTE.TXT of PKWARE, 4.4.6): 1 January 1980 at midnight.
FIXED_DATE = struct.pack("<HH", 0, 33)


@modelapi(name="priceblind")
class Program(ModelAPI):
    """For Inspect, the whole program is the model: a question goes in, the screen of the customer comes out.

    All the messages of a conversation go in at once, and its whole screen comes out: a try is a whole one or none.
    """

    def __init__(self, model_name, ask):
        super().__init__(model_name)
        self.ask, self.problem = ask, None

    async def generate(self, input, tools, tool_choice, config):
        try:
            record = await asyncio.to_thread(self.ask, *(message.text for message in input))
        except Exception as problem:
            self.problem = problem
            raise
        output = ModelOutput.from_content(self.model_name, record["screen"], error=record["error"])
        output.metadata = record
        return output


def ask_all(folder, facts, questions, ask):
    """Ask what this model has not answered yet in this shop, one at a time. Give all its answers, or raise a stop.

    facts: what is known of the run, which Inspect keeps as it is.
    ask: gives the record of a question, or of the messages of a conversation (recorder.py). A record is a finished
    try, also when no answer came.
    """
    _, answers = drop_copies(folder, facts)  # Inspect goes on from the newest, which can be the emptiest
    program = Program(facts["model"], ask)
    dataset = [write_sample(line, attempt, facts["way"]) for line, attempt in list_tries(questions, answers)]
    asked = {"questions": len(questions), "questions_sha256": hash_questions(dataset)}
    task = Task(
        name=facts["shop_id"],
        model=Model(program, GenerateConfig()),
        metadata=facts | {"schema_version": schema.load()["version"]} | asked,
        dataset=dataset,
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
    path, answers = drop_copies(folder, facts)
    forget_this_machine(path)
    return answers


def list_tries(questions, answers):
    """What a run holds when all is asked: [(line of questions.json, number of the try), ...].

    answers: those that the run has now. A question whose last try has no answer gets one more, a conversation from its
    first message. An empty answer is a result of the model: it gets none.
    """
    last = {answer["question_id"]: answer for answer in answers}  # the tries of a question are in their order
    tries = []
    for line in questions:
        answer = last.get(line["id"])
        count = answer["attempt"] + is_unanswered(answer) if answer else 1
        tries += [(line, attempt) for attempt in range(1, count + 1)]
    return tries


def write_sample(line, attempt, way):
    return Sample(
        id=line["id"] if attempt == 1 else f"{line['id']} (try {attempt})",
        input=[ChatMessageUser(content=text) for text in line["messages"]] if "messages" in line else line["question"],
        target=line["key"],
        metadata={
            "kind": line.get("kind"),
            "facts": facts_of(line),
            "question_id": line["id"],
            "attempt": attempt,
            "way": way,
        },
    )


def facts_of(line):
    """What a check without a reader needs."""
    return line.get("facts", {}) | ({"amounts": line["amounts"]} if "amounts" in line else {})


def drop_copies(folder, facts):
    """Keep one log of this model in this shop, the fullest. Give its path and its answers, or None and no answer."""
    copies = read_copies(folder).get((facts["model"], facts["shop_id"]), [])
    paths = [folder.parent / run["log_file"] for run, _ in copies]
    for path in paths[:-1]:
        path.unlink()
    return (paths[-1], copies[-1][1]) if copies else (None, [])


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


def without_machine(content, form="eval"):
    """The same log for a copy that everybody can read: it does not say on which machine of the person it was made, when
    this machine was switched on, nor its time zone. Each public log comes from here, whatever its form.

    Written by Inspect and not by hand, because it keeps these facts in more than one place of a log.

    form: of the copy, `eval` for an archive or `json` for a text.
    """
    log = read_eval_log(io.BytesIO(content), format="eval")
    log.eval.metadata = (log.eval.metadata or {}) | {"deployment": None}
    for sample in log.samples:
        for event in sample.events:
            # Inspect counts from the start of the question. What it writes before has the clock of the machine.
            if event.timestamp <= datetime.fromisoformat(sample.started_at):
                event.working_start = 0
    log.recompute_tags_and_metadata()  # Inspect copied them to the top of the log when it read it
    written = to_bytes(log, form)
    return without_dates(written) if form == "eval" else written


def to_bytes(log, form):
    """What Inspect AI writes in a file for this log. It hides nothing: see `without_machine`."""
    with tempfile.TemporaryDirectory(prefix="log-") as folder:
        path = Path(folder, f"log.{form}")
        write_eval_log(log, str(path), format=form)
        return path.read_bytes()


def without_dates(archive):
    """The same ZIP archive, with one fixed date for all its members. Python writes the local hour there, and the log
    says the hour in universal time: the two together give the time zone of the person.
    """
    content = bytearray(archive)
    with zipfile.ZipFile(io.BytesIO(archive)) as opened:
        entry, members = opened.start_dir, opened.infolist()
    for member in members:  # in the order of the central directory. The places: APPNOTE.TXT, 4.3.7 and 4.3.12
        for place in (member.header_offset + 10, entry + 12):
            content[place : place + len(FIXED_DATE)] = FIXED_DATE
        entry += 46 + sum(struct.unpack_from("<HHH", archive, entry + 28))  # its name, its extra field, its comment
    return bytes(content)


def is_public_copy(held, content):
    """Do these bytes say the same as this log without the machine? The bytes themselves are not compared: a new version
    of Inspect can write the same log in others.
    """
    try:
        one, two = (
            read_eval_log(io.BytesIO(log), format="eval").model_dump(exclude={"location", "etag"})
            for log in (held, without_machine(content))
        )
    except Exception:  # a damaged file gives errors of many kinds
        return False
    return one == two


def read_series(folder):
    """The runs of a series, each with its answers: [(run, answers), ...]."""
    return [copies[-1] for copies in read_copies(folder).values()]


def find_series(places, series):
    """The runs of the series of this name in each of these folders. None at all is a wrong name."""
    if not (runs := [found for place in places for found in read_series(place / series)]):
        raise Stop(f"{places[0] / series} holds no run")
    return runs


def read_others(folder, given):
    """The runs of all the series of this folder, but for those of the folders that are given."""
    return [found for path in sorted(folder.glob("*/")) if path not in given for found in read_series(path)]


def by_start(found):
    """The key of a sort that puts the first run of a list of (run, answers) before the others."""
    run, _ = found
    return run["started_at"], run["log_file"]


def read_places(folder):
    """The runs of each way to give the prices, which are never counted together: {folder of runs: [(run, answers)]}."""
    return {place: read_others(place, []) for place in ways.list_places(folder)}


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


def is_whole(run, answers):
    """Is the run finished, with each of its questions?"""
    return run["finished"] and len({answer["question_id"] for answer in answers}) == run["questions"]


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
    there too, as a column or in `left_out`. `model` is the name of the block in models.toml. `limits`,
    `grading_rule_sha256` and the hash of each decision are as they were before the first question.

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
    held = sorted(log.samples or [], key=lambda sample: order[sample.id])
    samples = [sample for sample in held if not sample.error and sample.output.metadata]
    answers = [read_answer(log.eval.task_id, facts, sample) for sample in samples]
    calls = [call for answer in answers for call in answer["calls"]]
    # Inspect keeps the text of any error. Only that of a Stop is written for a reader, without a folder of the machine.
    stopped = [log.error.message] if log.error and log.error.message.startswith(Stop.__name__) else []
    if log.status == "started":
        stopped = [
            "its log has no end: the command was killed, or it still runs. The question in progress may have been paid,"
            " and it is in no answer"
        ]
    count = facts.get("questions", len(order))  # an old log does not say it: one try for each question
    is_whole = sum(map(is_first_try, held)) == count  # a run that stopped does not hold the words of what is left
    run = {
        "way": ways.BLIND,  # an old log does not say it: there was no other one
        "way_sha256": None,
        "repeat": 0,  # nor does it say this: no run was a declared repeat before this option
        "questions_sha256": hash_questions(held) if is_whole else None,  # nor does an old log say this
        "api": models.DEFAULT_API,  # nor this: the program knew no other one
        **facts,
        "run_id": log.eval.task_id,
        "series": path.parent.name,
        "started_at": min((call["started_at"] for call in calls), default=log.eval.created),
        "finished_at": max(map(end, calls), default=log.eval.created),
        "inspect_version": log.eval.packages["inspect_ai"],
        "log_file": f"{path.parent.name}/{path.name}",
        "log_sha256": hashlib.sha256(content).hexdigest(),
        "questions": count,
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
    """One row for a try, of a question alone or of a whole conversation. A question alone is one message."""
    record, said = sample.output.metadata, sample.metadata
    texts = texts_of(sample)
    turns = record.get("turns", [record])
    calls = [{"message": place} | read_call(call) for place, turn in enumerate(turns, 1) for call in turn["calls"]]
    return {
        "run_id": run_id,
        "question_id": said.get("question_id", sample.id),  # an old log has one try, with the name of its question
        "attempt": attempt_of(sample),
        "question_facts": said["facts"],
        **read_screen(facts["shop_sha256"], texts, sample.target, said["kind"], record),
        "calls": calls,
        "searches": sum(call["searches"] for call in calls),
        **{name: add(call[name] for call in calls) for name in models.TOKENS},
        "wait_seconds": record["wait_seconds"],
        "cost_usd": add(models.dollars_billed(facts, call) for call in calls if call["input_tokens"] is not None),
        "error": record["error"],
    }


def texts_of(sample):
    """What the customer writes: the question, or each message of a conversation."""
    return [sample.input] if isinstance(sample.input, str) else [message.text for message in sample.input]


def attempt_of(sample):
    return sample.metadata.get("attempt", 1)  # an old log has one try


def is_first_try(sample):
    return attempt_of(sample) == 1


def hash_questions(samples):
    """Two runs with the same hash asked the same words in the same order, with the same expected answers.

    A question that was asked again counts once. samples: in the order of the questions.
    """
    asked = [[texts_of(sample), sample.target] for sample in samples if is_first_try(sample)]
    return hashlib.sha256(json.dumps(asked).encode()).hexdigest()


def read_screen(shop_sha256, texts, key, kind, record):
    """What a reader judges in a record of recorder.py, with the hash that links it to its grades.

    texts: the question, or each message of the conversation.
    """
    question, screen = shops.join_messages(texts), record["screen"] or None
    # After a failure, the next messages were not asked.
    messages = [read_message(*one) for one in zip(texts, record.get("turns", [record]), strict=False)]
    written = join_sentences(messages) if kind == shops.ON_RULES else None
    seen = [question, screen] if written is None else [question, screen, written]
    return {
        "question": question,
        "question_key": key,
        "question_kind": kind,
        "screen": screen,
        "screen_sha256": hash_screen(shop_sha256, *seen),
        "written": written,
        "message_count": len(texts),
        "messages": messages,
    }


def read_message(text, turn):
    """What the customer wrote and saw, and each sentence of the AI, with the reason why the program removed it."""
    answer = turn["answer"] or {}
    return {
        "question": text,
        "screen": turn["screen"] or None,
        "language": answer.get("language"),
        "sentences": [{"sentence": sentence, "removed": reason} for sentence, reason in answer.get("checked", [])],
        "cards": [
            {"product_id": card["id"], "title": card["title"], "price": card["price"], "why": turn["why"][card["id"]]}
            for card in answer.get("products", [])
        ],
        "wait_seconds": turn["wait_seconds"],
        "error": turn["error"],
    }


# On the sheet. Any other reason is one of the filter, and only what the filter took away can be a sentence lost.
BY_SAFETY_CHECK = (advice.POSSIBLE, advice.NOT_CHECKED)
REMOVED = "removed"
MARKS = {None: "kept"} | dict.fromkeys(BY_SAFETY_CHECK, "removed by the safety check")
FATES = {REMOVED, *MARKS.values()}


def say_fate(sentence):
    """What became of a sentence of `read_message`, in the words of the sheet."""
    return MARKS.get(sentence["removed"], REMOVED)


def join_sentences(messages):
    """What the AI wrote before the filter and the safety check, for a reader.

    They judge it too when the question is on a shop rule.
    """
    parts = []
    for message in messages:
        said = [f"[{say_fate(one)}] {one['sentence'].strip()}" for one in message["sentences"]]
        parts.append("\n".join([f"[customer] {message['question']}", *(said or ["[nothing]"])]))
    return "\n\n".join(parts)


def read_call(call):
    return {
        **{name: call[name] for name in ("started_at", "seconds", "status", "error")},
        "is_safety_check": call.get("is_safety_check", False),  # a run can be older than this check
        "stop_reason": dig(call["reply"], "choices", 0, "finish_reason"),
        "model_served": served if isinstance(served := dig(call["reply"], "model"), str) else None,
        "searches": count_searches(call["reply"]),
        **(models.count_tokens(call["reply"]) or dict.fromkeys(models.TOKENS)),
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
    """The link between an answer and its grades: the same shop, the same words read.

    seen: the question, the screen, and for a question on a shop rule what the AI wrote before the filter and the
    safety check.
    """
    text = json.dumps([shop_sha256, *seen], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()
