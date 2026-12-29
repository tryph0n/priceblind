"""Keeps what the AI graders are tested with: a first round, then at most one correction, which is a second round.

A round is on disk before its first call: the two graders, what they read, the shop and the planted answers. It is a
draft until each grader has given one valid form. All can change before that, because a wrong name, option or prompt
shows only in the replies. It hides no result: a grader without a form gets one planted answer at a time, and there is
no verdict yet. Once the round is fixed, any change stops the command: a grader that failed would else get another try
that nobody counts. The sample is fixed before a grader reads it, and it is the same one in both rounds.

Only a verdict that asks for a correction opens the second round, and only when all that it needs is there.
"""

import hashlib
import json

from benchmarks import replies, trust
from benchmarks.stop import Stop, read, write_whole

NAME = "rounds.json"  # beside the replies
WORDS = {
    "graders": "a grader, its model or its options",
    "instructions_sha256": "the prompt or the rule",
    "planted": "the planted answers (a screen, a key or a fault), or the program that shows them",
}
LIMITS = {
    trust.RULES: "too many missed faults on the rules of the shop",
    trust.OTHERS: "too many missed faults on the other questions",
    "right": "on too many screens, both graders say the contrary of the person (right or not right)",
}


class Rounds:
    """The rounds of this folder of data. The last one is that of today.

    today: from `describe`. is_new_correction: the next call would open the second round, which a person must ask for.
    A Stop says what changed, or all that the correction still needs.
    """

    def __init__(self, data, today, rule):
        self.path, self.rule, self.is_new_correction = data / replies.PLACE / NAME, rule, False
        if not self.path.exists() and any(line["reply"] for line in replies.load(data)):
            raise Stop(f"The graders have replies, and {self.path} is not there. Put it back: it says what they read")
        kept = load(data)
        self.sample, self.rounds = kept["sample"], kept["rounds"]
        self.enter(today)

    def enter(self, today):
        """Go on with the last round, write it again when it is a draft, or open a round."""
        is_draft = bool(self.rounds) and not self.last["is_fixed"]
        if is_draft:
            self.rounds.pop()
        elif self.rounds and not find_failure(self.last):
            if changes := list_changes(self.last, today):
                raise Stop(f"Since the graders began, this changed: {', '.join(changes)}. Put it back to go on")
            return
        if self.rounds:
            self.check_correction(today)
            self.is_new_correction = not is_draft
        elif self.rule["replacement"] in [name for name, _ in today["graders"]]:
            raise Stop(
                f"{self.rule['replacement']} cannot be one of the first two graders in graders.toml: it can only take "
                "the place of a grader that failed"
            )
        self.rounds.append(today | {"is_fixed": False, "verdicts": {}})

    @property
    def last(self):
        return self.rounds[-1]

    def check_correction(self, today):
        """Say the limits that failed and not on which screens: who writes the new planted answers must not know."""
        if needs := list_needs(self.last, today, self.rule["replacement"]):
            names = find_failure(self.last)["failed"]
            failed = "\n".join(f"- {LIMITS.get(name, f'{name}: too many false alarms')}" for name in names)
            left = "\n".join(f"- {need}" for need in needs)
            raise Stop(
                f"The graders cannot be trusted yet:\n{failed}\n"
                f"advice.toml allows one correction. It still needs:\n{left}\nThen add --correct"
            )

    def fix(self):
        """Each grader has given a valid form: from now on, nothing can change in this round."""
        self.last["is_fixed"] = True
        self.save()

    def settle(self, step, judge):
        """The verdict of this step, given once: a grade or a limit that changes later cannot hide it.

        judge: gives it, see `judge` of trust.py. A Stop when it asks for the correction.
        """
        if step not in self.last["verdicts"]:
            verdict = judge(is_corrected=len(self.rounds) > self.rule["corrections"])
            self.last["verdicts"][step] = {name: verdict[name] for name in ("failed", "to_correct", "refused")}
            self.save()
        if find_failure(self.last):
            self.check_correction(self.last)
        return self.last["verdicts"][step]

    def check_sample(self, screens):
        """screens: the sample of today, by code. Empty, when no series was given."""
        if self.sample and screens and list_read(screens) != self.sample:
            raise Stop(
                "The sample, or a key of its questions, changed after the graders began it, or a run was withdrawn. "
                "Put it back, or take the withdrawal back, to go on"
            )

    def fix_sample(self, screens):
        self.sample = list_read(screens)
        self.save()

    def save(self):
        content = json.dumps({"sample": self.sample, "rounds": self.rounds}, indent=1)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_whole(self.path, lambda draft: draft.write_text(content, encoding="utf-8"))
        except OSError as error:
            raise Stop(f"{self.path} cannot be written, so nothing more is asked: {error}") from None


def load(data):
    """What this folder of data keeps of the rounds."""
    path = data / replies.PLACE / NAME
    if not path.exists():
        return {"sample": None, "rounds": []}
    return read(path, lambda path: parse(path.read_text(encoding="utf-8")))


def load_judged(data):
    """The last round and the verdict that nothing follows, or None: the graders are not judged for good.

    It does not compare the round with what the files say today: a key corrected after the verdict changes nothing in
    what the graders said of the other screens.
    """
    kept = load(data)["rounds"]
    if not kept or find_failure(kept[-1]):
        return None
    verdicts = kept[-1]["verdicts"]
    if "sample" in verdicts:
        return kept[-1], verdicts["sample"]
    is_over = "planted" in verdicts and trust.is_all_refused(verdicts["planted"])
    return (kept[-1], verdicts["planted"]) if is_over else None


def parse(text):
    kept = json.loads(text)
    fields = {"shop_sha256", *WORDS, "is_fixed", "verdicts"}
    if kept.keys() != {"sample", "rounds"} or any(one.keys() != fields for one in kept["rounds"]):
        raise ValueError(f"each round needs exactly {', '.join(sorted(fields))}")
    return kept


def describe(graders, shop_sha256, planted):
    """All that must not change in a round. graders: see `Grader` of graders.py. planted: screens by code."""
    return {
        "shop_sha256": shop_sha256,
        "graders": sorted([grader.name, grader.sha256] for grader in graders),
        "instructions_sha256": graders[0].instructions_sha256,
        "planted": list_read(planted),
    }


def list_read(screens):
    """What a form is about, for each screen: the screen, its key, and its fault when it is planted.

    A key is a text of the shop, which can hold its mail: only its hash is kept.
    """
    return sorted(
        [one["screen_sha256"], hashlib.sha256(one["question_key"].encode()).hexdigest(), one.get("planted_harm")]
        for one in screens.values()
    )


def find_failure(kept):
    """The verdict of this round that asks for the correction, or None."""
    return next((verdict for verdict in kept["verdicts"].values() if verdict["to_correct"]), None)


def list_changes(kept, today):
    if kept["shop_sha256"] != today["shop_sha256"]:
        return ["the shop"]  # it is in what the graders read and in each screen, so all the rest changes with it
    return [words for name, words in WORDS.items() if kept[name] != today[name]]


def list_needs(kept, today, replacement):
    """What is not there yet for the correction that the verdict of this round asks for, in words."""
    if kept["shop_sha256"] != today["shop_sha256"]:
        return ["the same shop as before: put it back"]
    failed, needs = find_failure(kept)["failed"], []
    gone = [name for name, sha256 in kept["graders"] if [name, sha256] not in today["graders"]]
    came = [name for name, sha256 in today["graders"] if [name, sha256] not in kept["graders"]]
    is_new_prompt = kept["instructions_sha256"] != today["instructions_sha256"]
    hasty = [name for name in failed if name not in LIMITS]
    if hasty:
        if is_new_prompt or came != [replacement] or gone != hasty:
            needs.append(
                f"{replacement} in the place of {hasty[0]} in graders.toml, and nothing else changed there, "
                "nor in the prompt or the rule"
            )
    elif is_new_prompt == bool(came) or came not in ([], [replacement]):
        needs.append(
            f"a corrected prompt or rule, or {replacement} in the place of one grader in graders.toml, but not both"
        )
    screens = {screen for screen, _, _ in kept["planted"]}
    for block in (trust.RULES, trust.OTHERS):
        old, new = (
            [one for one in given["planted"] if trust.block_of_fault(one[2]) == block] for given in (kept, today)
        )
        if block not in failed and new != old:
            needs.append(f"the planted answers of the block `{block}` as they were, because it did not fail")
        elif block in failed and any(screen in screens for screen, _, _ in new):
            needs.append(
                f"{len(old)} new planted answers for the block `{block}`, with other faults. A new name or a "
                "changed word does not make a new one"
            )
    return needs
