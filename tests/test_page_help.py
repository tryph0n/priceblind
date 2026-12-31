"""The French help of the page to grade says what benchmarks/grading_rule.md says."""

from page_bridge import export, run_page

from benchmarks import grading_set, sheet

WORDS = "results_page/site/screens/grade-help-words.js"


def test_the_french_help_was_read_again_since_the_last_change_of_the_grading_rule():
    [compared] = run_page([export("screens/grade-help-words.js", "RULE")])

    now = grading_set.shorten(sheet.hash_rule())
    assert compared == now, (
        f"benchmarks/grading_rule.md changed. Read HELP and GRADE_MEANS in {WORDS} beside it, correct what is not true "
        f'any more, then write RULE = "{now}" there.'
    )
