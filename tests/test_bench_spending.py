import pytest

from benchmarks import spending
from benchmarks.spending import KeptBudget
from benchmarks.stop import Stop


@pytest.fixture
def path(tmp_path, monkeypatch):
    """The file of the counts. Each test begins on 1 July 2027."""
    set_day(monkeypatch, "2027-07-01")
    return tmp_path / "graders/spent.json"


def set_day(monkeypatch, day):
    monkeypatch.setattr(spending, "now", lambda: f"{day}T23:59:00.000Z")


def test_a_later_command_counts_what_an_earlier_one_spent_on_another_day(path, monkeypatch):
    first = KeptBudget(path, "paid", 1.0)
    first.set_aside(0.5)
    first.give_back(0.25)
    set_day(monkeypatch, "2027-07-02")
    second = KeptBudget(path, "paid", 1.0)
    second.set_aside(0.75)  # the last dollar can be used whole
    with pytest.raises(Stop, match=r"\$1\.0000 of \$1 is spent, .* raise --limit"):
        KeptBudget(path, "paid", 1.0).set_aside(0.0001)


def test_a_call_that_a_kill_cut_stays_counted_at_its_highest_cost(path):
    KeptBudget(path, "paid", 1.0).set_aside(0.5)  # and nothing says what became of it
    assert KeptBudget(path, "paid", 1.0).spent() == 0.5


def test_a_limit_for_each_day_begins_again_the_next_day_and_not_before(path, monkeypatch):
    free = KeptBudget(path, "free", 0.1, each_day=True)
    free.set_aside(0.1)
    with pytest.raises(Stop, match="00:00 UTC"):
        free.set_aside(0.01)
    set_day(monkeypatch, "2027-07-02")
    free.set_aside(0.1)


def test_a_call_that_ends_after_midnight_gives_back_to_the_day_when_it_began(path, monkeypatch):
    free = KeptBudget(path, "free", 0.1, each_day=True)
    free.set_aside(0.1)
    set_day(monkeypatch, "2027-07-02")
    free.give_back(0.05)
    assert free.spent() == 0
    set_day(monkeypatch, "2027-07-01")
    assert free.spent() == 0.05


def test_two_pots_are_counted_apart(path):
    KeptBudget(path, "paid", 1.0).set_aside(1.0)
    free = KeptBudget(path, "free", 0.1, each_day=True)
    free.set_aside(0.1)
    assert (free.spent(), KeptBudget(path, "paid", 1.0).spent()) == (0.1, 1.0)


@pytest.mark.parametrize(
    "count",
    ['{"2027-07-01": 44', '{"2027-07-01": NaN}}', '{"2027-07-01": -1}}'],
    ids=["cut", "no number", "below zero"],
)
def test_a_damaged_count_never_allows_to_spend(path, count):
    path.parent.mkdir()
    path.write_text(f'{{"paid": {count}', encoding="utf-8")
    with pytest.raises(Stop, match="cannot be used"):
        KeptBudget(path, "paid", 45).set_aside(0.01)


def test_a_count_that_cannot_be_written_stops_the_command_before_the_call(path):
    path.parent.write_text("a file in place of the folder", encoding="utf-8")
    with pytest.raises(Stop, match="cannot be written, so the spend cannot be counted"):
        KeptBudget(path, "paid", 1.0).set_aside(0.5)
