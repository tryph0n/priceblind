"""Says which files of a test can leave this machine, and sends them when it is asked to. Guide: benchmarks/README.md

uv run --env-file FILE --group bench python -m benchmarks.backup SERIES ...
uv run --env-file FILE --group bench python -m benchmarks.backup SERIES ... --send OWNER/NAME
uv run --env-file FILE --group bench python -m benchmarks.backup --send OWNER/NAME

--public goes with each of them for a dataset that everybody can read.

What is on a server cannot be taken back, so each doubt is a refusal, and no option skips the check.
"""

import argparse
import hashlib
import io
import itertools
import json
import re
import struct
import tempfile
import tomllib
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import zstandard

from benchmarks import (
    dataset,
    final,
    graders,
    hub,
    logs,
    models,
    private,
    provisional,
    replies,
    repository,
    rounds,
    schema,
    sheet,
    shops,
    ways,
    whole_test,
    withdrawals,
)
from benchmarks.stop import Stop, nothing_sent, whole_path

BESIDE = {".eval-set-id", "eval-set.json", "logs.json"}  # Inspect writes them for itself: they are not sent

NOT_OVER = (
    "the whole test has begun here, and nothing is public before its final result is kept, nor after a change of a run,"
    " a grade or a withdrawal. Finish its steps (benchmarks/README.md), then type benchmarks.grade with all its series:"
    " it keeps the result, or says what is still open"
)

UNGRADED = (
    "an answer waits for a grade, and a run is public only once all its answers have one. To grade them, type"
    " benchmarks.grade with this series and --reader 1, or benchmarks.provisional for the grades of an AI. For the"
    " answers that only a repeat shows, benchmarks.waiting with the series of the test and --read-repeats gives them"
    " one by one. If a whole test judged this run, type its report again, with the series of every whole test of this"
    " folder"
)


class Refusal(Exception):
    """Why a file must stay here: the kind of the problem, never what was found. A terminal is copied in reports."""


@dataclass
class Log:
    """A log whose source is right: what was read of it, and what must be searched in all the files that go with it."""

    content: bytes
    texts: dict[str, str]
    run: dict
    answers: list[dict]
    public: set  # what everybody can read already, in the files of its shop
    values: dict[str, str]  # what must be nowhere, with its kind


class Check:
    """Tries each file, and keeps why it must stay here. One refusal, and none can leave."""

    def __init__(self, data):
        self.refusals = {}  # (name, reason): nothing. The same one can come from two runs
        # What must be nowhere, with its kind.
        self.values = dict.fromkeys(map(str, (Path.home(), repository.FOLDER, data)), "a folder of this machine")

    def attempt(self, name, act, *given):
        try:
            return act(*given)
        except Refusal as reason:
            self.refuse(name, str(reason))
        except Stop:
            self.refuse(name, "it cannot be read. benchmarks.history says why")
        except Exception as error:  # of any kind, and its text can quote the file
            self.refuse(name, f"it cannot be checked ({type(error).__name__})")

    def refuse(self, name, reason):
        self.refusals.setdefault((name, reason))

    def end(self):
        if self.refusals:
            shown = [describe(name, reason, self.values) for name, reason in self.refusals]
            raise Stop("\n".join([*shown, "\nSo no file can leave this machine"]))


def main():
    given, held = read_command(), []
    with nothing_sent():
        files = check(given.data, given.series, given.public)
        if given.send:
            server, files = prepare(given.data, given.send, files, given.public)
            held = server.files
        show(files)
        if given.public:
            show_what_stays(given.data, {*files, *held})
    if not given.send:
        print("\nThe check found nothing against these files. Nothing was sent. --send OWNER/NAME sends them")
        return
    names = ", ".join(dict.fromkeys(given.series))
    try:
        number = server.send(files, f"Add {names}" if names else "Update the grades, withdrawals, tables or page")
    except Stop as problem:
        raise SystemExit(f"\n{problem}") from None
    who = "public" if given.public else "private"
    print(f"\nThese files are in {server.name}, which is {who}, in the commit {number}")


def read_command():
    parser = argparse.ArgumentParser(prog="python -m benchmarks.backup", description=__doc__.partition("\n")[0])
    parser.add_argument(
        "series", nargs="*", help="names given to benchmarks.run. None: --send sends the later grades and withdrawals"
    )
    parser.add_argument("--data", type=whole_path, default=logs.DATA, help=f"runs and grades: {logs.DATA} by default")
    parser.add_argument("--send", metavar="OWNER/NAME", help="send them to this dataset of Hugging Face, private")
    parser.add_argument(
        "--public", action="store_true", help="the dataset is public, on purpose: everybody can read it, for ever"
    )
    given = parser.parse_args()
    if not given.series and not given.send:
        parser.error("name a series, or give --send alone for the grades and withdrawals written since the last copy")
    return given


def show(files):
    lines = [f"{name}  {len(content) / 1000:.1f} kB" for name, content in files.items()]
    print("\n".join(lines), flush=True)  # now: what goes wrong next is said after it, in a file too


def show_what_stays(data, public):
    """The logs of the other runs, which nobody checked: a person can still have to grade them.

    public: the names of the files that leave, and of those that the dataset holds.
    """
    found = [path for place in ways.list_places(data / "runs") for path in sorted(place.glob("*/*.eval"))]
    if names := [name for path in found if (name := path.relative_to(data).as_posix()) not in public]:
        reason, values = "it is not in this copy, and nobody checked it", Check(data).values
        print("\n".join(["", *(describe(name, reason, values) for name in names)]), flush=True)


def prepare(data, name, files, is_public):
    """The dataset with this name, and all that must change in it: {name: bytes}.

    files: those of new series, checked. What was written since about the runs that it holds goes with them.

    A download can be long, and the whole test can begin meanwhile. So the rule of a public copy is applied once more at
    the end, when all that leaves is in memory: nothing written after that can enter the copy.
    """
    server = hub.Dataset(name, is_public)
    dataset.compare(server.files, files, data)
    with tempfile.TemporaryDirectory(prefix="dataset-") as place:
        folder = Path(place).resolve()
        server.download(folder)
        dataset.compare_logs(folder, data, is_public)
        try:
            for path, content in check_later_notes(data, folder).items():
                files[path] = dataset.merge(path, files.get(path, b""), content)
            changed = dataset.fill(folder, files, server.name, is_public)
        except Stop as problem:  # this folder is gone when a person reads its name
            raise Stop(str(problem).replace(str(folder), server.name)) from None
    if is_public:
        last = Check(data)
        refuse_early(data, files, last)
        last.end()
    if not changed:
        raise Stop("The dataset holds all the grades and withdrawals of its runs already: there is nothing to send")
    return server, changed


def check(data, series, is_public=False):
    """The files that can leave, as they were read: {name: bytes}. A file can change after the check: send these bytes.

    They are the logs of these series, and what was written about them: withdrawals, grades, provisional grades, and the
    replies of the AI graders. One refusal, and none can leave, or a series would look complete on the server without
    its bad run.

    is_public: everybody will read them, also the person who grades. So a log does not describe this machine, and
    nothing leaves too early, see `refuse_early`.
    """
    kept, checked, found = repository.ask_server() if series else [], Check(data), {}
    for path in list_logs(data / "runs", dict.fromkeys(series)):
        name = path.relative_to(data).as_posix()
        if log := checked.attempt(name, read_log, path, data, kept, is_public):
            found[name] = log
    for log in found.values():
        checked.values |= log.values
    notes = read_notes(data, [(log.run, log.answers) for log in found.values()], checked)
    add_keys_of_graders(notes, checked)
    numbers = Counter(log.run["run_id"] for log in found.values())
    # As `logs.read_copies` sorts them: the tables hold one run of a model in a shop for each series.
    pairs = {name: (Path(name).parent, log.run["model"], log.run["shop_id"]) for name, log in found.items()}
    in_tables = Counter(pairs.values())
    files = {}
    for name, log in found.items():
        if numbers[log.run["run_id"]] > 1:
            checked.refuse(name, "another file of these series holds the same run")
        elif is_public and in_tables[pairs[name]] > 1:
            checked.refuse(name, "its series has another run of this model in this shop, and the tables hold only one")
        checked.attempt(name, search, {"its name": name} | log.texts, checked.values, log.public)
        files[name] = log.content
    files |= search_notes(notes, set().union(*(log.public for log in found.values())), checked)
    if is_public:
        refuse_early(data, files, checked)
    checked.end()
    return files


def check_later_notes(data, folder):
    """What was written here about the runs of the dataset, and is not in it yet: {name: bytes}.

    folder: the files of the dataset. A run can be graded again or withdrawn after its copy, and no series brings this.
    """
    checked, runs = Check(data), list(itertools.chain(*logs.read_places(folder / "runs").values()))
    notes = {}
    for name, content in read_notes(data, runs, checked).items():
        held = dataset.read_held(folder, name)
        if dataset.merge(name, held, content) != held:
            notes[name] = content
    add_keys_of_graders(notes, checked)
    kept = repository.ask_server() if notes else []
    seen, public = "\n".join([*notes, *(content.decode() for content in notes.values())]), set()
    # The planted answers are about no run, and a reply on them can quote the public e-mail of their shop.
    of_planted = {shops.GARDEN.name} if any(line["planted"] for line in list_replies(notes)) else set()
    for run, answers in runs:
        name = name_log(run)
        # The key of a model that nobody uses any more is not asked for, when nothing new is about its runs.
        is_named = any(number in seen for number in (run["run_id"], *(answer["screen_sha256"] for answer in answers)))
        if is_named:
            checked.values |= checked.attempt(name, list_values, run) or {}
        if is_named or run["shop_id"] in of_planted:
            public |= checked.attempt(name, read_shop, run, answers, kept) or set()
    files = search_notes(notes, public, checked)
    checked.end()
    return files


def describe(name, reason, values):
    """The line of a refusal. A name can hold a secret too: of the file, or of a text in it, which the reason gives."""
    if private.search(name, values):
        name = "a file whose name holds what must not be shown"
    if private.search(reason, values):
        reason = "it holds what must not be shown in the name of one of its texts"
    return f"{name}: {reason}"


def list_logs(folder, series):
    """The logs of these series, for each way to give the prices: their answers are compared, so they go together."""
    for name in series:
        found = [path for place in ways.list_places(folder) for path in place.glob("*/") if path.name == name]
        if not found:
            raise Stop(f"There is no series {name} here")
        for one in found:
            paths = [path for path in list_folder(one) if path.name not in BESIDE]
            if not paths:
                raise Stop(f"The series {name} holds no run")
            yield from paths


def list_folder(folder):
    """What is in it: nothing, when nobody made it. A folder that cannot be read must not look empty."""
    try:
        return sorted(folder.iterdir())
    except OSError as error:
        if isinstance(error, FileNotFoundError) and not folder.is_symlink():  # a link can lead to a disk that is away
            return []
        raise Stop(f"The folder {folder.name} cannot be read ({type(error).__name__})") from None


def read_notes(data, runs, checked):
    """What was written about these runs, and nothing about another one: {name: bytes}.

    The replies of the AI graders on the planted answers go with any run, as the file of the rounds: they say how far to
    trust the others.
    """
    if not runs:
        return {}
    places = ways.list_places(data / "runs")
    paths = {withdrawals.locate(place, run["run_id"]) for place in places for run, _ in runs}
    screens = {answer["screen_sha256"] for _, answers in runs for answer in answers}
    found = {}
    for path in itertools.chain(*(list_folder(place / withdrawals.PLACE) for place in places)):
        if path in paths:
            name = path.relative_to(data).as_posix()
            found[name] = checked.attempt(name, read_withdrawal, path, data)
    # Without the provisional grades, the tables of a copy would have empty columns that are full here.
    of_lines = {"grades": sheet.parse_session, provisional.PLACE: provisional.parse, replies.PLACE: replies.parse}
    for place, parse in of_lines.items():
        for path in list_folder(data / place):
            if path.suffix == ".jsonl":
                name = path.relative_to(data).as_posix()
                found[name] = checked.attempt(name, read_grades, path, data, screens, parse)
    lists = [(file, final.parse_hashes) for file in (final.DRAWN, final.LOOKED)]
    for file, parse in ((rounds.NAME, rounds.parse), *lists):
        if (path := data / replies.PLACE / file).exists():
            name = path.relative_to(data).as_posix()
            found[name] = checked.attempt(name, read_parsed, path, data, parse)
    return {name: content for name, content in found.items() if content}


def list_replies(notes):
    """The lines of the AI graders in these notes."""
    files = (one for name, one in notes.items() if name.startswith(dataset.REPLIES) and name.endswith(".jsonl"))
    return [line for content in files for line in replies.parse(content.decode())]


def add_keys_of_graders(notes, checked):
    """Search the keys of the graders too, when some of their replies would leave."""
    for name in sorted({line["grader"] for line in list_replies(notes)}):
        block = checked.attempt(name, lambda name: graders.load()["models"][name], name)
        checked.values |= (block and checked.attempt(name, list_keys, name, block)) or {}


def search_notes(notes, public, checked):
    for name, content in notes.items():
        checked.attempt(name, search, {"its name": name, "its text": content.decode()}, checked.values, public)
    return notes


def read_file(path, data):
    """The bytes of a file of this folder, read once."""
    if any(place.is_symlink() for place in (path, *path.parents) if place.is_relative_to(data) and place != data):
        raise Refusal("a symbolic link leads to it, maybe out of this folder")
    if not path.is_file():
        raise Refusal("it is not a file")
    return path.read_bytes()


def refuse_early(data, files, checked):
    """A person who grades must see no result before their grades, and nobody can take a public copy back.

    During the whole test, nothing leaves. Before it, only what leaves is judged, from its bytes. The other runs stay
    here, so nobody has to find them all: a search that forgets one would be a copy sent too early. After it, the runs
    that its final result settles can leave, and another run is judged as before the test.

    files: all that leaves, {name: bytes}.
    """
    settled = whole_test.load_settled(data)
    # Their names too: the folder can be gone since its files were read.
    if settled is None and (has_begun(data) or any(name.startswith(dataset.REPLIES) for name in files)):
        for name in list_names_of_logs(files) or ["what was written since the last copy"]:
            checked.refuse(name, NOT_OVER)
        return
    for name in checked.attempt("the grades", list_waiting, files, settled or ()) or ():
        checked.refuse(name, UNGRADED)


def list_names_of_logs(files):
    return [name for name in files if name.endswith(".eval")]


def has_begun(data):
    """Did the whole test begin in this folder? Its first step is the test of the AI graders, which makes their folder.

    What this folder holds is not read: a file that is empty, damaged or lost would say that nothing began. The answer
    stays yes after the test: whole_test.py says when it is over.
    """
    return replies.PLACE in [path.name for path in list_folder(data)]


def list_waiting(files, settled=()):
    """The logs with an answer that has no grade, of a person or provisional. An answer that never came needs none, nor
    does one of a withdrawn run.

    settled: the numbers of the runs that the final result of the whole test settles. Their grades can be those of the
    AI graders, which only this result makes count.

    Each log is read alone, and not with `logs.read_series`, which keeps one run of a model in a shop.
    files: the logs, with the grades and the withdrawals that go with them, {name: bytes}.
    """
    runs = {name: logs.read_run(Path(name), files[name]) for name in list_names_of_logs(files)}
    withdrawn = {Path(name).stem for name in files if Path(name).parent.name == withdrawals.PLACE}
    texts = {name: content.decode() for name, content in files.items() if name.endswith(".jsonl")}
    of_ai = [provisional.parse(text) for name, text in texts.items() if name.startswith(f"{provisional.PLACE}/")]
    first_look = provisional.keep_last(itertools.chain(*of_ai))
    of_persons = {name: sheet.parse_session(text) for name, text in texts.items() if name.startswith("grades/")}
    by_persons = sheet.by_screen(sheet.sort(of_persons))
    # With the keys of the day: a key corrected since does not make a provisional grade wait again.
    bare = [
        (name, answer)
        for name, (run, answers) in runs.items()
        for answer in answers
        if run["run_id"] not in {*withdrawn, *settled} and answer["screen"] and not provisional.find(answer, first_look)
    ]
    folders = {shops.GARDEN, *(shops.HERE / run["shop_id"] for run, _ in runs.values())}
    logs.use_present_keys(runs.values(), shops.load_questions(folder for folder in folders if folder.exists()))
    return sorted(
        {
            name
            for name, answer in bare
            if not (provisional.find(answer, first_look) or sheet.find_grade_of_persons(answer, by_persons))
        }
    )


def name_log(run):
    """The name of the log of this run in the data."""
    return (ways.locate(Path("runs"), run["way"]) / run["log_file"]).as_posix()


def read_log(path, data, kept, is_public):
    if path.suffix != ".eval":
        raise Refusal("this kind of file is not known here. Move it out of the folder of the series")
    content = read_file(path, data)
    if is_public:
        content = logs.without_machine(content)  # first: what is searched below is what leaves
    texts = read_archive(content)
    if is_public and any(map(private.names_machine, texts.values())):
        raise Refusal("it still describes this machine: Inspect AI wrote these facts in a new place")
    run, answers = logs.read_run(path, content)
    if not run["finished"] or len({answer["question_id"] for answer in answers}) != run["questions"]:
        raise Refusal("its run is not finished")
    if logs.mark(run):
        raise Refusal("the program that made it is not in a commit, or had changes")
    commit = run["program_commit"]
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit) or not repository.is_kept(commit, kept):
        raise Refusal(
            "the commit of its program is not on main, and no tag holds it, on the server, "
            "or git cannot see it here (a shallow clone: git fetch --unshallow)"
        )
    return Log(content, texts, run, answers, read_shop(run, answers, kept), list_values(run))


def read_archive(content):
    """The texts of a compressed log: {name: text}. A tool that searches the file itself sees none of them.

    Nothing else can be in it, because nobody would see what it says. Not looked at: the fixed fields of the archive,
    about 40 bytes for each text. No program writes a secret there.
    """
    texts, end = {}, 0
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for member in archive.infolist():
            # The lengths are in APPNOTE.TXT of PKWARE: 4.3.7 here, 4.3.12 and 4.3.16 below.
            place = member.header_offset
            more = place + 30 + len(member.filename.encode())
            start = more + int.from_bytes(content[place + 28 : place + 30], "little")
            known = place == end
            end = start + member.compress_size
            # The sizes again (4.5.3), in a log that Inspect wrote while it asked.
            sizes = struct.pack("<HHQQ", 1, 16, member.file_size, member.compress_size)
            if not known or content[more:start] not in (b"", sizes) or not holds_only(content[start:end], member):
                raise Refusal("its archive holds more than its texts")
            texts[member.filename] = archive.read(member).decode()  # an error, when the checksum is not the same
            json.loads(texts[member.filename])
    if len(content) != end + sum(46 + len(name.encode()) for name in texts) + 22:  # also when two have one name
        raise Refusal("its archive holds more than its texts")
    return texts


def holds_only(packed, member):
    """Is the text of this member all that these bytes hold? zipfile stops at the size that it was told, in silence."""
    if member.compress_type == zipfile.ZIP_STORED:
        return len(packed) == member.file_size
    deflated = member.compress_type == zipfile.ZIP_DEFLATED
    unpacker = zlib.decompressobj(wbits=-15) if deflated else zstandard.ZstdDecompressor().decompressobj()
    size = len(unpacker.decompress(packed))
    return size == member.file_size and unpacker.eof and not unpacker.unused_data


def read_shop(run, answers, kept):
    """What everybody can read in the files of the shop, which must be those of this repository, questions included.

    The content is the proof, and not the folder of the day: a shop can be tried first and committed after.
    """
    place, expected = f"benchmarks/{run['shop_id']}", run["shop_files_sha256"]
    for commit in itertools.chain([run["program_commit"]], repository.list_versions(place, kept)):
        files = {name: repository.read_file(commit, f"{place}/{name}") for name in expected}
        # All of them in one commit: a mix of two versions is a shop that nobody published.
        if all(one is not None and hashlib.sha256(one).hexdigest() == expected[name] for name, one in files.items()):
            break
    else:
        raise Refusal("the files of its shop are not those of this repository")
    known = {shops.words_of(line) for line in json.loads(files["questions.json"])}
    if {answer["question"] for answer in answers} - known:
        raise Refusal("one of its questions is not in this repository")
    return set().union(*(private.find_forms(content.decode()) for content in files.values()))


def list_values(run):
    """The key of the provider and the parts of its address that are not public, as this machine has them now."""
    settings = repository.read_file(run["program_commit"], "benchmarks/models.toml").decode()
    return list_keys(run["model"], tomllib.loads(settings)["models"][run["model"]])


def list_keys(name, block):
    """The values that connect to the model of this block, with their kind."""
    try:
        return {models.read_variable(name, variable): f"the value of {variable}" for variable in list_variables(block)}
    except Stop as problem:
        raise Refusal(f"what is not known cannot be searched. {problem}") from None


def list_variables(block):
    """The names of what connects to the model of this block: its key, and the parts of its address."""
    return [*re.findall(models.VARIABLE, block["url"]), *filter(None, [block.get("key_env")])]


def read_withdrawal(path, data):
    content = read_file(path, data)
    schema.check(withdrawals.Withdrawal, json.loads(content.decode()), path)
    return content


def read_parsed(path, data, parse):
    content = read_file(path, data)
    parse(content.decode())
    return content


def read_grades(path, data, screens, parse):
    """The lines about these screens or a planted answer only: the others can be about a shop that is not public."""
    lines = [(line, json.loads(line)) for line in read_file(path, data).splitlines(keepends=True)]
    kept = [line for line, said in lines if said["screen_sha256"] in screens or said.get("planted")]
    content = b"".join(kept)
    parse(content.decode())
    return content


def search(texts, values, public):
    """texts: {where: text}. The refusal says the first place of each kind."""
    found = {}
    for where, text in texts.items():
        for kind in private.search(f"{where}\n{text}", values, public):
            found.setdefault(kind, where)
    if found:
        raise Refusal(f"it holds {', '.join(f'{kind} (in {where})' for kind, where in sorted(found.items()))}")


if __name__ == "__main__":
    main()
