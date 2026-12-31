"""Checks each file of the site before it is published: what is on a server cannot be taken back.

The list of what can leave is closed. A file is one that the main branch of the server holds, or one that Inspect AI
writes in a viewer of the same logs, or a log, or the data of the page. Anything else is refused, whatever it holds.

The names of the fields are closed too, in data.json and in a log, but for the record of each answer. The files of the
shop of a run, the options of its model, what serves it and its limits must be in what the server holds. The rules on
private texts are those of benchmarks.backup. A refusal names the file and the kind of what is wrong, never the words.

The site holds data.json compressed, and the answers to grade when there are some. This check reads the text that each
one gives, and refuses a file that holds anything beside this text. Who grades must not know the model, so the answers
to grade must not name one either.

What this check does not see, so a person must know it:

- a fact on the machine as the value of a field that is known: a word in the name of a series, in the sentence that
  marks a run, in the JSON that data.json keeps as a text
- a fact on the machine in the record of an answer, under another name than `deployment`
- a private text in base64, with the codes of HTML or of an address, or cut in several texts
- in data.json, the digits after the point of a decimal number: a cost has those of a bank account
- a key or an account whose variable is not set now, or is not named in the present models.toml and graders.toml
- the folder of the logs under another path than its real one, such as a link
- the name of this machine with other capitals, or inside a longer word
- in the answers to grade, a model that names itself in other words than those of models.toml, and a run that is in the
  tables: only `build` reads the runs

It also refuses what is public, in two cases. The name of the machine is an ordinary word, such as "server", and a text
has this word. Or only a tag of the server holds the files of the shop, of the models or of the limits, and not `main`.
"""

import hashlib
import json
import os
import re
import socket
import tempfile
import tomllib
from pathlib import Path

from benchmarks import backup, basis, graders, grading_set, hub, logs, models, private, repository, schema, shops
from benchmarks.stop import Stop
from results_page import to_grade, viewer
from results_page.data import pack, unpack, write_json
from results_page.fields import FIELDS

SOURCE = "results_page/site"
FONTS = Path("fonts")  # of the page, the same files as those of docs/
DATA = Path("data.json.gz.txt")  # data.json, as `pack` of data.py writes it
TO_GRADE = Path("to-grade.json.gz.txt")  # what to_grade.py describes, written in the same way
VIEWER = Path("viewer")
OF_LOGS = VIEWER / "logs"
LISTING = VIEWER / viewer.LISTING
# What the server holds, as the last `git fetch` saw it: this command makes no request. A clone without this branch, or
# without its history, refuses the site: a CI job that publishes needs all of it. The whole name, because git reads
# "origin/main" as a tag of this machine when there is one.
PUBLIC = f"refs/remotes/{repository.SERVER}/main"
NOT_OURS = f"it is not a file of the page on the main branch of {repository.SERVER}, nor one of its viewer"
DESCRIBED = "it describes the machine that asked, or names this one"
# The fields of a public log, {location: names}, but for its answers and the facts of its run. Inspect AI knows many
# more, such as the address of the repository, the arguments of the task and the packages of the machine. It leaves out
# the empty ones. When a new version fills another one, read what it holds before you add it here. At each upgrade of
# Inspect AI, read the names of the fields in the record of an answer too: nothing here closes them.
HEADER = {
    "": ("version", "status", "eval", "plan", "results", "stats", "invalidated", "total_samples", "tags"),
    "eval": (
        *("eval_set_id", "eval_id", "run_id", "created", "task", "task_id", "task_version", "task_display_name"),
        *("task_attribs", "task_args", "task_args_passed", "solver_args_passed", "dataset", "model"),
        *("model_generate_config", "model_args", "config", "packages", "metadata"),
    ),
    "eval.dataset": ("samples", "sample_ids", "shuffled"),
    "eval.config": (
        *("epochs", "fail_on_error", "continue_on_fail", "score_on_error", "max_samples", "max_tasks"),
        *("sandbox_cleanup", "sandbox_prebuilt", "log_samples", "log_realtime", "log_images", "log_buffer"),
        "score_display",
    ),
    "eval.packages": ("inspect_ai",),
    "plan": ("name", "steps", "config"),
    "plan.steps": ("solver", "params", "params_passed"),
    "plan.steps.params": ("tool_calls",),
    "results": ("total_samples", "completed_samples", "scores"),
    "stats": ("started_at", "completed_at", "model_usage", "role_usage", "connection_limit_history"),
}
# The facts of a run that hold names themselves. Each one is compared with a file that the server holds.
COMPARED = {"model_options", "serving", "limits", "shop_files_sha256"}


def check_site(folder, data):
    """Give the files of this site, {file: bytes}, or stop with the reasons when one of them must not be published.

    Publish these bytes, and not the files: one can change after the check. The logs are first, because the others are
    compared with them: the other files are checked when each log is right.

    folder: the whole site, with the viewer in `viewer`. data: where its logs were read, a name that must be nowhere.
    """
    checked = backup.Check(data.resolve())  # a relative one can be an ordinary word
    checked.values |= list_values()
    listed = checked.attempt("the site", list_files, folder) or []
    files = {file: checked.attempt(file.as_posix(), backup.read_file, folder / file, folder) for file in listed}
    checked.end()
    held = {file: content for file, content in files.items() if is_log(file)}
    public = set()
    for file, content in held.items():
        public |= checked.attempt(file.as_posix(), check_log, file, content, checked.values) or set()
    checked.end()
    proven = make_viewer_again(held)
    for file, content in files.items():
        if file == DATA:
            checked.attempt(file.as_posix(), check_data, content, checked.values, public)
        elif file == TO_GRADE:
            checked.attempt(file.as_posix(), check_to_grade, content, checked.values)
        elif file not in held and content not in (proven.get(file), read_ours(file)):
            checked.refuse(file.as_posix(), NOT_OURS)
    checked.end()
    return files


def list_values():
    """The keys and the accounts that are set now, with their kind."""
    blocks = [*models.load()["models"].values(), *graders.load()["models"].values()]
    names = {hub.TOKEN}.union(*map(backup.list_variables, blocks))
    values = {os.environ.get(name, "").strip(): f"the value of {name}" for name in names}
    values.pop("", None)
    return values


def list_files(folder):
    """The path of each file of the site, and of each link, that `read_file` refuses."""
    if folder.is_symlink():
        raise backup.Refusal("a symbolic link leads to it")
    return [path.relative_to(folder) for path in walk(folder)]


def walk(folder):
    try:
        found = backup.list_folder(folder)
    except Stop:
        raise backup.Refusal("it is not a folder that can be read, or one of its folders is not") from None
    if not found:
        raise backup.Refusal("it is not there, or one of its folders is empty")
    for path in found:
        if path.is_dir() and not path.is_symlink():
            yield from walk(path)
        else:
            yield path


def is_log(file):
    return file.is_relative_to(OF_LOGS) and file.suffix == ".json" and file != LISTING


def check_log(file, content, values):
    """Refuse a log that is not a public copy, or that holds a private text. Give what is public in its shop."""
    text = content.decode()
    if describes_machine(f"{file}\n{text}"):
        raise backup.Refusal(f"{DESCRIBED}. Take the log of the public dataset")
    # A field that Inspect does not know, or the first of two with one name: only a reader of the text would see it.
    if viewer.convert(content, "json", "json") != content:
        raise backup.Refusal("it holds more than its log: Inspect AI does not write the same text from it")
    archive = viewer.convert(content, "json", "eval")  # the rules of benchmarks.logs read no other form
    run, answers = logs.read_run(file, archive)
    try:
        schema.check_facts(run, file)
    except Stop:
        raise backup.Refusal("its run holds a fact that benchmarks/schema.toml does not know") from None
    check_names(json.loads(text))
    if not logs.is_public_copy(archive, archive):
        raise backup.Refusal(f"{DESCRIBED}. Take the log of the public dataset")
    public = read_public_shop(run, answers)
    compare_with_public(run)
    backup.search({"its name": file.as_posix(), "its text": text}, values, public)
    return public


def read_public_shop(run, answers):
    """As `read_shop` of benchmarks.backup, in what is public: the commit of the program can be on this machine only."""
    return backup.read_shop(run | {"program_commit": PUBLIC}, answers, [PUBLIC])


def describes_machine(text):
    """As `names_machine`, and does it name this machine? The name is a whole word: "mac" is not in "stomach"."""
    name = re.compile(rf"(?<![^\W_]){re.escape(socket.gethostname())}(?![^\W_])")
    return private.names_machine(text) or any(name.search(level) for level in private.decode(text))


def check_names(log):
    """Refuse a log with a field that no public copy fills, outside its answers."""
    # The last one is a copy of eval.metadata: Inspect writes it again from there.
    header = {name: value for name, value in log.items() if name not in ("samples", "metadata")}
    facts = {name: value for name, value in log["eval"]["metadata"].items() if name not in COMPARED}
    header["eval"] = log["eval"] | {"metadata": facts}
    if unknown := sorted(set(find_unknown(header, HEADER | {"eval.metadata": facts}))):
        raise backup.Refusal(f"it holds what no public log has: {', '.join(unknown)}")


def find_unknown(held, known, location=""):
    """The locations of the fields that are not in this list, {location: names}.

    Where no name is known, somebody chose it, and it can say anything: the location above it is given.
    """
    if isinstance(held, list):
        for one in held:
            yield from find_unknown(one, known, location)
    elif isinstance(held, dict):
        for name, value in held.items():
            here = f"{location}.{name}".removeprefix(".")
            if name in known.get(location, ()):
                yield from find_unknown(value, known, here)
            else:
                yield here if location in known else location


def compare_with_public(run):
    """Refuse a run whose api, options, serving or limits were never in the files that the server holds.

    Their names are free, so only the whole value is a proof. A run keeps those of its first day: each version counts.
    """
    blocks = [block for rules in read_versions("models.toml") for block in rules["models"].values()]
    asked = [(models.find_api(block), block["options"], block.get("serving")) for block in blocks]
    if (run["api"], run["model_options"], run["serving"]) not in asked:
        raise backup.Refusal("no version of benchmarks/models.toml on the server has the api and options of its model")
    if run["limits"] not in [basis.describe_limits(rules["first_test"]) for rules in read_versions("advice.toml")]:
        raise backup.Refusal("no version of benchmarks/advice.toml on the server has its limits")


def read_versions(name):
    """What each version of this file of benchmarks/ says, as a log keeps it, among those that the server holds."""
    path = f"benchmarks/{name}"
    contents = [repository.read_file(commit, path) for commit in repository.list_versions(path, [PUBLIC])]
    return [models.write_dates(tomllib.loads(content.decode())) for content in contents if content is not None]


def make_viewer_again(held):
    """All that Inspect AI writes for these logs, {file: bytes}. held: the logs of the site, {file: bytes}."""
    if not held:
        return {}
    with tempfile.TemporaryDirectory(prefix="results-page-") as folder:
        source, out = Path(folder, "logs"), Path(folder, "site")
        for file, content in held.items():
            copy = source / file.relative_to(OF_LOGS)
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(content)
        viewer.bundle(source, out / VIEWER)
        return {path.relative_to(out): path.read_bytes() for path in walk(out)}


def read_ours(file):
    """The file of the page that has this path, as the server holds it, or None."""
    home = "docs" if file.parent == FONTS else SOURCE
    return repository.read_file(PUBLIC, f"{home}/{file.as_posix()}")


def read_packed(content):
    """The text and the data of a file that `pack` wrote, or a refusal when it holds more than what a reader sees."""
    text = unpack(content)
    # gzip has a place for a name and a comment, and base64 for other signs: `unpack` passes over them without a word.
    if pack(text) != content:
        raise backup.Refusal("results_page.data does not write the same file from its text. Make the site again")
    if describes_machine(text):
        raise backup.Refusal(DESCRIBED)
    data = json.loads(text)
    if write_json(data) != text:  # of two fields with one name, a parser keeps the last only
        raise backup.Refusal("results_page.data does not write the same text from it")
    return text, data


def check_data(content, values, public):
    text, data = read_packed(content)
    if not isinstance(data, dict) or set(data) != set(FIELDS[""]) or list(find_unknown(data, FIELDS)):
        raise backup.Refusal("it does not have the fields that results_page.data writes")
    if data["is_invented"] is not False:
        raise backup.Refusal("it holds rounds that nobody measured")
    # Without the digits after the point: a cost has those of a bank account. A card that a program read as a decimal
    # number has all of its own before it.
    whole = json.loads(text, parse_float=lambda digits: int(float(digits)))
    backup.search({"its text": json.dumps(whole, ensure_ascii=False)}, values, public)


def check_to_grade(content, values):
    """Refuse answers to grade that name a model, or whose question, key or rule is not on the server as it is now."""
    text, data = read_packed(content)
    if not to_grade.has_form(data):
        raise backup.Refusal("it does not have the fields and the values that results_page.to_grade writes")
    if data["is_invented"]:
        raise backup.Refusal("it holds answers that no AI gave")
    answers = data["answers"]
    code = grading_set.name_set(data["rule"], [answer["code"] for answer in answers])
    if data["set"] != code or [(answer["number"], answer) for answer in answers] != grading_set.number_all(answers):
        raise backup.Refusal("its numbers or its code are not those of its answers")
    rule = repository.read_file(PUBLIC, "benchmarks/grading_rule.md")
    if rule is None or grading_set.shorten(hashlib.sha256(rule).hexdigest()) != data["rule"]:
        raise backup.Refusal(f"its grading rule is not the one on the main branch of {repository.SERVER}")
    public = set().union(*(check_questions(shop, answers) for shop in {answer["shop"] for answer in answers}))
    if names_model(text):
        raise backup.Refusal("it names a model of benchmarks/models.toml, and who grades must not know it")
    backup.search({"its text": text}, values, public)


def check_questions(shop, answers):
    """Refuse a question or a key that this shop does not have on the server now. Give what is public in its files."""
    place = f"benchmarks/{shop}"
    settings, questions = (repository.read_file(PUBLIC, f"{place}/{name}") for name in ("shop.toml", "questions.json"))
    if settings is None or questions is None:
        raise backup.Refusal(f"one of its shops is not on the main branch of {repository.SERVER}")
    known = {(line["id"], shops.words_of(line), line["key"]) for line in json.loads(questions)}
    asked = {
        (grading_set.read_question_id(one["code"]), shops.join_messages(one["messages"]), one["key"])
        for one in answers
        if one["shop"] == shop
    }
    if asked - known:
        raise backup.Refusal(
            "one of its questions or of its expected answers is not in the questions.json of its shop on the main"
            f" branch of {repository.SERVER}"
        )
    catalog = repository.read_file(PUBLIC, f"{place}/{tomllib.loads(settings.decode())['catalog']}")
    return set().union(*(private.find_forms(content.decode()) for content in (settings, questions, catalog)))


def names_model(text):
    """Does it hold a name of a model of models.toml, of now or of any version on the server?

    The capitals and the signs between the words do not count: "Name 5.5" is also "name-5-5". But a name is whole:
    "Name 5" is not in "Name 50". A label also counts without its effort and its provider, "Name 5" for "Name 5, high
    effort (Provider)", when a digit shows that it is no ordinary word.
    """
    names = set()
    for rules in [models.load(), *read_versions("models.toml")]:
        for key, block in rules["models"].items():
            label = block.get("label", "")
            names |= {key, label, block.get("name", ""), block.get("model_id", "")}
            names |= {short for short in [re.split(r"[,(]", label)[0].strip()] if re.search(r"\d", short)}
    words = filter(None, (re.findall(r"[^\W_]+", name) for name in names))
    forms = "|".join(sorted({r"[\W_]*".join(one) for one in words}))
    pattern = re.compile(rf"(?<![^\W_])(?:{forms})(?![^\W_])", re.IGNORECASE)
    return any(pattern.search(level) for level in private.decode(text))
