import json
import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_grade as grading
import test_bench_run as asking
from test_bench_grade import ALL_RIGHT, BITS, NO_IDEA, WRONG

from benchmarks import calculator, logs, shops, withdrawals
from benchmarks.stop import Stop

folder, answered, command, read_as = grading.folder, grading.answered, grading.command, grading.read_as
provider, settings, folders, ask_models = asking.provider, asking.settings, asking.folders, asking.command
MARKS = {"12 €": WRONG} | ALL_RIGHT


@pytest.fixture
def withdraw(tmp_path, monkeypatch):
    """Withdraw the run of a series. Return its number and its file."""
    monkeypatch.setattr(withdrawals, "now", lambda: "2027-07-01T08:00:00.000Z")

    def write(series, replaced_by=None):
        runs = logs.read_others(tmp_path / "runs", [])
        numbers = {run["series"]: run["run_id"] for run, _ in runs}
        withdrawals.write(tmp_path / "runs", runs, numbers[series], "An old catalogue", numbers.get(replaced_by))
        return numbers[series], tmp_path / f"runs/withdrawn/{numbers[series]}.json"

    return write


def test_a_withdrawn_run_gives_no_verdict_and_is_named_until_it_is_taken_back(answered, command, read_as, withdraw):
    answered("morning", "small", BITS, NO_IDEA)
    answered("evening", "small", BITS, "It costs 12 €.")
    read_as("1", MARKS, "morning", "evening")
    before = command("morning", "evening")
    assert "| Small (Example) | stopped by a limit | 1, FAILS |" in before[1]
    number, file = withdraw("evening")
    status, shown = command("morning", "evening")
    assert status is None
    assert f"WITHDRAWN on 2027-07-01, not counted: evening, Small (Example), run {number}: An old catalogue\n" in shown
    assert "| Small (Example) | cannot say yet | 0, cannot say yet |" in shown
    assert "- Small (Example), cannot say yet: runs: 1 of 2" in shown and "12 €" not in shown
    file.unlink()
    assert command("morning", "evening") == before


def test_a_withdrawn_run_of_another_series_is_named_and_does_not_stop_the_verdict(answered, command, read_as, withdraw):
    answered("morning", "small", BITS, "It costs 12 €.")
    for series in ("noon", "evening"):
        answered(series, "small", BITS, NO_IDEA)
    read_as("1", MARKS, "morning", "noon", "evening")
    assert "| Small (Example) | no verdict |" in command("noon", "evening")[1]
    number, _ = withdraw("morning", replaced_by="noon")
    shown = command("noon", "evening")[1]
    assert "| Small (Example) | go on with new questions |" in shown and "NOT COUNTED" not in shown
    assert f"not counted: morning, Small (Example), run {number} (replaced by run " in shown


def test_series_with_only_withdrawn_runs_say_that_there_is_no_verdict(answered, command, withdraw):
    answered("morning", "small", BITS, NO_IDEA)
    withdraw("morning")
    status, shown = command("morning")
    assert status is None and "Each run of these series is withdrawn" in shown and "| Small" not in shown


def test_a_reader_does_not_read_a_withdrawn_run_and_learns_nothing_of_it(answered, command, withdraw, folder):
    answered("morning", "small", BITS, "It costs 12 €.")
    answered("evening", "small", BITS, NO_IDEA)
    withdraw("morning")
    shown = command("morning", "evening", "--reader", "1")[1]
    assert "2 of 2 screens to grade" in shown
    told = shown.replace(str(folder), "") + grading.sheet_of(folder, 1).read_text(encoding="utf-8")
    assert not any(word in told for word in ("12 €", "Small", "An old catalogue"))


@pytest.mark.parametrize(
    "text, problem",
    [
        (
            '{"withdrawn_on": "2027-07-01", "withdrawn_reason": "Wrong", "replaced_by": null}',
            ": no run has the number X",
        ),
        ("{", " cannot be used"),
    ],
    ids=["a run that is not there", "a file that cannot be read"],
)
def test_a_withdrawal_that_cannot_be_right_stops_the_report_and_not_the_sheet_of_a_reader(
    answered, command, folder, text, problem
):
    answered("morning", "small", BITS, NO_IDEA)
    path = folder / "runs/withdrawn/X.json"
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    status, shown = command("morning")
    assert status.startswith(f"{path}{problem}") and shown == ""
    status, shown = command("morning", "--reader", "1")
    assert status is None and "2 of 2 screens to grade" in shown


def test_published_figures_leave_when_one_of_their_runs_is_withdrawn_and_can_come_back(
    answered, command, read_as, withdraw, folder, monkeypatch
):
    monkeypatch.setattr(calculator, "PAGE", folder / "modeles.js")
    monkeypatch.setattr(shops, "GARDEN", folder / "tools")
    calculator.PAGE.write_text('const CALCULATOR = {"limits": {}, "models": []};\n', encoding="utf-8")
    for series in ("morning", "evening"):
        answered(series, "small", BITS, NO_IDEA, shop_source="code")
    read_as("1", ALL_RIGHT, "morning", "evening")
    command("morning", "evening", "--page")
    before = calculator.PAGE.read_text(encoding="utf-8")
    assert '"broken": []' in before
    number, file = withdraw("evening")
    assert f"loses its figures in the calculator: a run of its test is withdrawn, {number}" in command("--page")[1]
    assert '"broken"' not in calculator.PAGE.read_text(encoding="utf-8")
    file.unlink()
    command("morning", "evening", "--page")
    assert calculator.PAGE.read_text(encoding="utf-8") == before


def test_a_withdrawn_run_is_replaced_by_another_series_and_never_finished(ask_models, provider, withdraw):
    for series in ("morning", "noon", "evening"):
        ask_models("new", series=series)
    provider.sent.clear()
    _, path = withdraw("morning")
    status, _ = ask_models("new", series="morning")
    assert "the run of this series is withdrawn" in status and not provider.sent
    assert "another name of series" in status and f"delete {path}, then type this command again" in status
    assert ask_models("new", series="night")[0] is None and len(provider.sent) == 9
    assert "began all the runs of the test already, in evening, night, noon" in ask_models("new", series="last")[0]


@pytest.mark.parametrize(
    ("wrong", "instead", "same"),
    [("morning", "again", "noon"), ("again", "morning", "again-2")],
    ids=["round", "repeat"],
)
def test_a_repeat_and_a_round_never_replace_each_other_and_a_run_of_the_same_number_does(
    ask_models, withdraw, tmp_path, wrong, instead, same
):
    for series, words in (("morning", []), ("noon", []), ("again", ["--repeat", "1"]), ("again-2", ["--repeat", "1"])):
        assert ask_models("new", *words, series=series)[0] is None
    with pytest.raises(Stop, match="about another number of repeat, so it does not replace"):
        withdraw(wrong, replaced_by=instead)
    assert not (tmp_path / "runs/withdrawn").exists()
    _, path = withdraw(wrong, replaced_by=same)
    assert json.loads(path.read_text(encoding="utf-8"))["replaced_by"]
