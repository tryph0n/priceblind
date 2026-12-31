"""Sends the site to its Space, where everybody can read it: what is there cannot be taken back.

So each doubt is a refusal, and no option skips a check or gives another Space. What leaves is the bytes that
`check_site` gave back, and only when the public dataset gives the same data. They go in one commit after the one that
was read: a send that stops leaves the page as it was.
"""

import json
import tempfile
from pathlib import Path

from benchmarks import backup, hub, repository
from benchmarks.credit import ADDRESS, DATASET, SPACE
from benchmarks.stop import Stop, nothing_sent
from results_page import check_site, viewer
from results_page.data import read_data, unpack, write_json

CARD = "README.md"
PAGE = "index.html"
NEEDED = (CARD, PAGE, check_site.DATA.as_posix(), (check_site.VIEWER / PAGE).as_posix())
# The one file of the Space that the site does not have and that stays. Hugging Face writes it: the kinds of files that
# it keeps on another host, then a line for each file of ours that it puts there.
RULES = ".gitattributes"
# Hugging Face writes a rule for a font, as for each binary file. It serves the small ones of the page from the host of
# the Space all the same, and the viewer can read its large ones from the other host: see viewer.py.
FONTS = (".woff", ".woff2", ".ttf")


def send(site, logs, is_public):
    """Say what changes in the Space, and make this change when the person wrote that it is for everybody.

    site: the folder that `build` wrote. logs: where its logs were read, see `check_site`.
    """
    with nothing_sent():
        if not logs.is_dir():
            raise Stop(f"{logs} is not a folder. Give the one of the logs that build was given")
        files = {file.as_posix(): content for file, content in check_site.check_site(site, logs).items()}
        commit = check_whole(files)
        check_dataset(files[check_site.DATA.as_posix()], commit)
        space, changed, gone = compare(files)
        show(space, changed, gone)
        if check_site.TO_GRADE.as_posix() in changed:
            print(
                f"\n{check_site.TO_GRADE} holds answers that wait for their grades. Their runs are not in {DATASET}:"
                " it gets them after the grades",
                flush=True,
            )
    if not is_public:
        print("\nNothing was sent. Everybody can read what the Space holds, for ever: --public sends these changes")
        return
    try:
        number = space.send(changed, gone, f"Show the dataset at {commit}")
    except Stop as problem:
        raise SystemExit(f"\n{problem}") from None
    print(f"\nThe site is in {ADDRESS}, in the commit {number}")


def check_whole(files):
    """Refuse a site that would not work in the Space, or that is only for this machine. Give its dataset commit.

    `check_site` says that each file can be read by everybody, and not that they are all there. files: {name: bytes}.
    """
    if missing := [name for name in NEEDED if name not in files]:
        raise Stop(f"The site has no {missing[0]}. Make it again with: python -m results_page build")
    check_card(files[CARD].decode())
    for name, content in files.items():
        if len(content) > viewer.LARGEST:
            raise Stop(
                f"{name} has more than {viewer.LARGEST // 1_000_000} MB. Hugging Face would keep it on another host,"
                " where the page cannot read it"
            )
    commit = json.loads(unpack(files[check_site.DATA.as_posix()]))["dataset_commit"]
    if not commit:
        raise Stop("This site was made for this machine only: its tables are in no commit of the dataset")
    return commit


def check_card(text):
    """Refuse a card that lets Hugging Face serve anything but the files that were checked.

    With `app_build_command`, it builds the site and serves the result: https://huggingface.co/docs/hub/spaces-sdks-static
    """
    settings = hub.read_settings(text)
    if settings.get("sdk") != "static" or settings.get("app_file") != PAGE or "app_build_command" in settings:
        raise Stop(f"{CARD} must say sdk: static and app_file: {PAGE}, and have no app_build_command")


def check_dataset(data, commit):
    """Refuse data that the public dataset does not give at its last commit, which must be the one that the site names.

    A site made from the tables of this machine can hold newer grades, under a commit where nobody finds them.

    data: the bytes of the data file of the site.
    """
    held = hub.Dataset(DATASET, is_public=True)
    if held.commit != commit:
        raise Stop(
            f"This site names the commit {commit} of {DATASET}, and the last one is {held.commit}. Make the site again"
            " from the last commit of the dataset"
        )
    with tempfile.TemporaryDirectory(prefix="dataset-") as place:
        folder = Path(place).resolve()
        held.download(folder)
        try:
            given = write_json(read_data(folder / "tables", commit))
        except Stop as problem:  # this folder is gone when a person reads its name
            raise Stop(f"{str(problem).replace(str(folder), DATASET)}. Then send them to the dataset") from None
    if given != unpack(data):
        raise Stop(
            f"The data of this site is not what the tables of {DATASET} give at the commit {commit}. Make the site"
            " again from a copy of this commit, and not from the tables of this machine"
        )


def compare(files):
    """The Space, what must be added or replaced in it, {name: bytes}, and the names of what goes away."""
    space = hub.Space(SPACE)
    if space.name != SPACE:
        raise Stop(f"{SPACE} is now {space.name}. If this is right, change the name in benchmarks/credit.py")
    if hidden := [name for name in space.files if Path(name).name == ".gitignore"]:
        raise Stop(
            f"{SPACE} holds {hidden[0]}, and Hugging Face leaves the files that it names out of a commit, without a"
            " word. Delete it on the site"
        )
    with tempfile.TemporaryDirectory(prefix="space-") as place:
        folder = Path(place).resolve()
        space.download(folder)
        check_rules(folder, [name for name in files if not name.endswith(FONTS)])
        held = {name: (folder / name).read_bytes() for name in space.files}
    changed = {name: content for name, content in files.items() if held.get(name) != content}
    gone = [name for name in space.files if name not in files and name != RULES]
    if not changed and not gone:
        raise Stop("The Space holds this site already: there is nothing to send")
    return space, changed, gone


def check_rules(folder, names):
    """Refuse when a rule of the Space sends one of these files to the other host, where the page cannot read it.

    A script would not run, and the viewer would stay on "Loading log…". git reads the rules, as Hugging Face does.

    folder: the files of the Space.
    """
    here = ("-C", str(folder))
    repository.git(*here, "init", "-q")
    answer = repository.git(*here, "check-attr", "-z", "filter", "--", *names)
    if answer is None:
        raise Stop(f"git cannot read the {RULES} of {SPACE}")
    fields = answer.split("\0")
    for name, value in zip(fields[::3], fields[2::3], strict=False):  # the answer ends with an empty field
        if value not in ("unspecified", "unset"):
            raise Stop(
                f"A rule in the {RULES} of {SPACE} keeps {name} on another host, where the page cannot read it. Take"
                " this rule away on the site"
            )


def show(space, changed, gone):
    """Say what the commit adds, replaces and takes away, before it is made."""
    who = {False: "public", True: "private"}.get(space.is_private, "public or private: it does not say")
    print(f"What changes in {space.name}, which is {who}")
    replaced = {name: content for name, content in changed.items() if name in space.files}
    added = {name: content for name, content in changed.items() if name not in replaced}
    for title, files in (("Added", added), ("Replaced", replaced)):
        if files:
            print(f"\n{title}:")
            backup.show(files)
    if gone:
        print("\n".join(["\nTaken away:", *gone]), flush=True)
