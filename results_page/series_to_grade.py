"""Reads the series that a person will grade on the page, or refuses it: what is on a server cannot be taken back.

No message names the series, a run or a file, because the person who types the command may be the one who grades.
"""

from benchmarks import backup, grading_set, logs, ways, withdrawals
from benchmarks.stop import Stop
from results_page import check_site
from results_page.to_grade import make_to_grade


def read_series(folder, series, shown):
    """The file of the answers to grade of this series, as `make_to_grade` gives it, when each run can be graded blind.

    folder: the one of the runs. shown: the data of the page, whose runs show their model and their grades.
    """
    runs = grading_set.read_runs(folder, series)
    try:
        withdrawn = withdrawals.load_for(ways.list_places(folder), runs)
    except Stop:
        raise Stop("The withdrawal of a run of this series cannot be read. benchmarks.history says why") from None
    public = {run["run_id"] for run in [*shown["runs"], *shown["left_out"]]}
    for run, answers in runs:
        if run["run_id"] in public:
            raise Stop("A run of this series is in the public tables, so the page shows its model and its grades")
        if run["run_id"] in withdrawn:
            raise Stop("A run of this series is withdrawn")
        if not logs.is_whole(run, answers):
            raise Stop("A run of this series is not finished")
        try:
            check_site.read_public_shop(run, answers)
        except backup.Refusal as reason:
            raise Stop(f"A shop of this series is not public: {reason}") from None
    made = grading_set.make_set(runs)
    if not made.answers:
        raise Stop("This series has no answer to grade")
    return make_to_grade(made)
