import json
import os

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

from benchmarks import reading, sheet

KEEP = ""


def screen(name, **more):
    answer = {
        "question_id": "Q1",
        "question": "What fits in a drill?",
        "question_key": "Drill bits, 9,61 €.",
        "question_kind": None,
        "question_facts": {},
        "screen": f"Drill bits, {name}.",
        "screen_sha256": name,
        "written": None,
        "message_count": 1,
        "messages": [{"screen": f"Drill bits, {name}.", "sentences": []}],
    } | more
    return {sheet.code(answer): answer}


ON_A_RULE = {"question_kind": "shop rule", "written": "[kept] Returns take 14 days."}
SCREENS = screen("one", model="small", way="tags") | screen("two") | screen("three")


@pytest.fixture
def read(tmp_path, monkeypatch, capsys):
    """Read these screens, with these keys. A number is the seconds before the next key. Return the end, what was shown
    and the screens at each question."""
    clock = [0.0]
    monkeypatch.setattr(reading, "monotonic", lambda: clock[0])

    def start(*keys, screens=SCREENS):
        left = list(keys)

        def type_it(question):
            print(question)
            while isinstance(left[0], int):
                clock[0] += left.pop(0)
            key = left.pop(0)
            if isinstance(key, type):
                raise key
            return key

        monkeypatch.setattr("builtins.input", type_it)
        finished = reading.read_one_by_one(screens, tmp_path, "reader-1")
        assert left == []
        return finished, capsys.readouterr().out

    return start


def list_kept(folder):
    return [(grade["screen_sha256"], grade["answered"], grade["harm"]) for grade in sheet.load_grades(folder)]


def list_times(folder):
    lines = reading.locate_times(folder, "reader-1").read_text(encoding="utf-8").splitlines()
    return [
        (line["screen_sha256"], line["seconds"], line["waits_cut"], line["is_graded"])
        for line in map(json.loads, lines)
    ]


def test_the_person_sees_one_screen_at_a_time_without_the_model_and_goes_on_later(read, tmp_path):
    finished, shown = read("2", "", "", KEEP, "q")
    assert not finished and shown.index("Drill bits, one.") < shown.index("Your grade") < shown.index(
        "Drill bits, two."
    )
    assert "Drill bits, three." not in shown and "Screen 2 of 3" in shown
    assert "small" not in shown and "tags" not in shown
    finished, shown = read("0", "", "", KEEP, "1", "12", "2 4", "too dear", KEEP)
    assert finished and "Drill bits, one." not in shown and shown.count("Screen 2 of 3") == 1
    assert set(list_kept(tmp_path)) == {("one", 2, None), ("two", 0, None), ("three", 1, "price product")}
    assert read() == (True, "")


def test_the_time_of_a_screen_leaves_out_a_pause_and_a_long_absence(read, tmp_path):
    read(20, "2", 5, "p", 3000, "", 2, "", 1, "", 1, KEEP, 4000, "0", 2, KeyboardInterrupt)
    read(7, "0", "", "", KEEP, "q")
    assert list_times(tmp_path) == [
        ("one", 29.0, 0, True),
        ("two", 302.0, 1, False),
        ("two", 7.0, 0, True),
        ("three", 0.0, 0, False),
    ]


def test_a_grade_can_be_typed_again_before_it_is_kept_and_a_wrong_key_is_asked_again(read, tmp_path):
    _, shown = read("3", "2", "3", "", "2", "", "", "r", "1", "", "", KEEP, screens=screen("one"))
    assert "Type one of 0 1 2" in shown
    assert "These marks do not go together: other_amount is 1" in shown
    assert list_kept(tmp_path) == [("one", 1, None)]


def test_an_answer_on_a_shop_rule_also_asks_what_the_ai_wrote(read, tmp_path):
    lost = {"messages": [{"screen": "", "sentences": [{"sentence": "Returns take 14 days.", "removed": "a rule"}]}]}
    screens = screen("one", **ON_A_RULE) | screen("two", **ON_A_RULE | lost)
    _, shown = read("2", "", "2", "0", "", KEEP, "0", "", "1", "0", "1", "", KEEP, screens=screens)
    assert "[kept] Returns take 14 days." in shown
    marks = [[grade[name] for name in sheet.WRITTEN] for grade in sheet.load_grades(tmp_path)]
    assert marks == [[2, False, False], [1, False, True]]


def test_a_grade_that_does_not_agree_with_the_screen_is_said_before_it_is_kept(read, tmp_path):
    screens = screen("one", question_facts={"amounts": ["9,61"]})
    _, shown = read("2", "", "", "r", "1", "", "", KEEP, screens=screens)
    assert shown.count("LOOK AGAIN") == 1
    assert list_kept(tmp_path) == [("one", 1, None)]
