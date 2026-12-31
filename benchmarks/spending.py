"""The dollars that the AI graders can spend, counted on disk: a stop or another day must not forget them."""

import json
import math

from benchmarks.recorder import now
from benchmarks.stop import Stop, read, write_whole


class KeptBudget:
    """The same calls as `Budget` of recorder.py. The highest cost of a call is on disk before the call.

    So a command killed in the middle of a call leaves this cost counted: the call may have been paid, and nobody knows.

    path: the file with all the counts, {pot: {day: dollars}}.
    pot: the graders with the same pot share one limit.
    each_day: the limit is for one day, which begins at 00:00 UTC, and not for all the days.
    """

    def __init__(self, path, pot, limit, each_day=False):
        self.path, self.pot, self.limit, self.each_day, self.day = path, pot, limit, each_day, None

    def spent(self):
        days = self.load().get(self.pot, {})
        return days.get(today(), 0.0) if self.each_day else sum(days.values())

    def set_aside(self, worst):
        spent = self.spent()
        if spent + worst > self.limit:
            raise Stop(self.refusal(spent, worst))
        self.day = today()
        self.add(worst)

    def refusal(self, spent, worst):
        """What the person reads when the next call could pass the limit. A command with no option --limit words it."""
        when = "today. The next day begins at 00:00 UTC" if self.each_day else "in all. To go on, raise --limit"
        return f"${spent:.4f} of ${self.limit:g} is spent, and the next call could cost ${worst:.4f}: {when}"

    def give_back(self, rest):
        self.add(-rest)  # to the day of the call, also when it ended after midnight

    def add(self, dollars):
        pots = self.load()  # again each time: the other grader writes in the same file
        days = pots.setdefault(self.pot, {})
        days[self.day] = round(days.get(self.day, 0.0) + dollars, 9)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_whole(self.path, lambda draft: draft.write_text(json.dumps(pots, indent=1), encoding="utf-8"))
        except OSError as error:  # on a full disk. `llm.ask` would take it for a failure of the network, and call again
            raise Stop(f"{self.path} cannot be written, so the spend cannot be counted: {error}") from None

    def load(self):
        """A file that is damaged stops the command: counted as empty, it would allow to spend all again."""
        return read(self.path, parse) if self.path.exists() else {}


def parse(path):
    pots = json.loads(path.read_text(encoding="utf-8"))
    if not all(0 <= dollars < math.inf for days in pots.values() for dollars in days.values()):
        raise ValueError("a count is not a number of dollars")  # NaN is never above a limit
    return pots


def today():
    return now()[:10]
