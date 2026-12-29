"""The only module that knows Hugging Face: what a dataset holds, and one commit in it.

Nothing here creates a dataset, deletes a file of it or changes who can see it: a person does this, on the site.
"""

from huggingface_hub import CommitOperationAdd, HfApi
from huggingface_hub.errors import RepositoryNotFoundError

from benchmarks import models
from benchmarks.stop import Stop

# Not HF_TOKEN: the library takes that one, or the login of this machine, when it is given none.
TOKEN = "PRICEBLIND_HF_TOKEN"
AGAIN = "Type the same command again. If the files arrived, it says that the dataset holds them already"


class Dataset:
    """A dataset as it was when it was read: its last commit, and the names of its files.

    is_public: what the person said of it. Another answer of the server is a Stop, both ways: a dataset can become
    public by accident, and a file made for a public one says less than it should in a private one.
    """

    def __init__(self, name, is_public):
        self.name, self.server = name, HfApi(token=models.read_variable(name, TOKEN))
        self.is_public = is_public
        try:
            found = self.server.dataset_info(name)
        except RepositoryNotFoundError:
            raise Stop(
                f"There is no dataset {name}, or this token cannot see it, or the token is wrong or expired. Create the"
                " dataset on the site, or give a token that can read it and write to it"
            ) from None
        except Exception as error:
            raise Stop(
                f"{name} cannot be read ({describe(error)}). Is it OWNER/NAME, is the token still good, and is the"
                " network there?"
            ) from None
        if is_public and found.private is not False:
            known = "is private" if found.private else "does not say if it is public"
            raise Stop(
                f"{name} {known}, and --public is for a dataset that everybody can read. Leave this word out, or see"
                " the settings of the dataset on the site"
            )
        if not is_public and found.private is not True:
            public = "is public: everybody can read all that it holds"
            known = public if found.private is False else "does not say if it is private"
            raise Stop(
                f"{name} {known}. Only a private dataset gets these files: see its settings on the site. For a dataset"
                " that you made public on purpose, add --public"
            )
        if not found.sha or found.siblings is None:
            raise Stop(f"{name} does not say its last commit or its files: a copy made meanwhile would not be seen")
        self.name = found.id  # the present one: the server also answers to an old name
        self.commit, self.files = found.sha, [file.rfilename for file in found.siblings]

    def download(self, folder):
        """Put its files in a new folder."""
        try:
            self.server.snapshot_download(self.name, repo_type="dataset", revision=self.commit, local_dir=folder)
        except Exception as error:
            way = "Try again"
            if is_refused(error):
                way = "This token has no access to them. See its rights, and if the dataset needs an access request"
            raise Stop(f"The files of {self.name} cannot be read ({describe(error)}). {way}") from None
        # Without the network, the library can give what is in the folder already.
        if lost := [name for name in self.files if not (folder / name).is_file()]:
            raise Stop(f"The files of {self.name} did not all arrive, such as {lost[0]}. Try again")

    def send(self, files, message):
        """Add or replace these files, {name: bytes}, in one commit. Give its number.

        It goes after the commit that was read, or nowhere: the server refuses it when another one came first. A Stop
        says what is on the server: from here on, nobody can say that nothing was sent.
        """
        changes = [CommitOperationAdd(name, content) for name, content in files.items()]
        try:
            done = self.server.create_commit(
                self.name, changes, commit_message=message, repo_type="dataset", parent_commit=self.commit
            )
        except (Exception, KeyboardInterrupt) as error:
            raise Stop(self.explain(error)) from None
        if doubt := self.doubt_privacy(self.look(), "the copy is in it"):
            raise Stop(doubt)
        return done.oid

    def look(self):
        """What the server says now, or None: it does not answer, or Ctrl+C did not let it."""
        try:
            now = self.server.dataset_info(self.name)
        except (Exception, KeyboardInterrupt):
            return None
        self.name = now.id  # a person can also rename it during the copy
        return now

    def doubt_privacy(self, now, copy):
        """What to do when the dataset is not surely private any more, or None. now: from `look`. copy: where it is."""
        if self.is_public:
            return None
        if now and now.private is False:
            return (
                f"{self.name} IS PUBLIC, and {copy}: everybody can read all that it holds. It was private just before."
                " Make it private now, on the site, and find who changed it. What was read cannot be taken back"
            )
        if not now or now.private is not True:
            return f"Nothing says if {self.name} is still private, and {copy}. See its page now"
        return None

    def explain(self, error):
        """Where the copy is after an error, as the server says it: the answer to a commit that was made can be lost."""
        stopped = isinstance(error, KeyboardInterrupt)
        what = "Stopped from the keyboard" if stopped else f"The copy stopped ({describe(error)})"
        now = self.look()
        if doubt := self.doubt_privacy(now, "this copy can be in it"):
            return f"{what}. {doubt}. {AGAIN}"
        if not now or not now.sha:
            return f"{what}, and {self.name} does not say its last commit: this copy can be in it. {AGAIN}"
        if now.sha != self.commit:
            return (
                f"{what}, and {self.name} has a new commit: another copy made at the same time, which is whole, or this"
                f" one, whose answer was lost. {AGAIN}"
            )
        right = " This token cannot write to it: change its rights on the site." if is_refused(error) else ""
        return (  # a server that got the whole request before Ctrl+C can still make the commit
            f"{what}. {self.name} is as it was, unless the server is still making this commit. Some files may have"
            f" reached it: without a commit, nobody sees them there.{right} {AGAIN}"
        )


def describe(error):
    """Its kind only: its text can hold an address or an answer of the server."""
    return " ".join(map(str, filter(None, [type(error).__name__, status(error)])))


def is_refused(error):
    """Did the server refuse the token, and not the request?"""
    return status(error) in (401, 403)


def status(error):
    return getattr(getattr(error, "response", None), "status_code", None)
