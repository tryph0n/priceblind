"""Two rounds, or two models, question by question."""

WORDS = {
    "of": "Answers of",
    "against": "against",
    "first": "The answers to read",
    "other": "What they are compared with",
    "why_same": "the other side",
    "why_not_asked": "not asked in this round",
    "why_other_shops": "asked for other shops only",
    "open": "Compare with another round or model",
    "open_round": "Compare with round {round}",
    "none_to_open": "To compare these answers, another round or another model is needed.",
    "leave": "Read {side}, alone",
    "same_side": "The two sides of the title are the same, {first}. Choose another model or another round for one of"
    " them.",
    "not_asked_first": "{first}, was not asked the questions that the filters keep. Choose another model or"
    " round in the title.",
    "not_asked_against": "{against}, was not asked the questions that are kept here. Choose another model or round for"
    " this side in the title.",
    "clear": "Or clear the filters",
    "for_side": "For {side}:",
    "for_newer": "For {side}, the newer of the two:",
    "count_worse": "{number} worse,",
    "count_better": "{number} better,",
    "count_moved": "{number} moved and still not right,",
    "count_same": "{number} the same, of {questions}.",
    "faults": "{number} with a new false or dangerous statement",
    "faults_other": "{number} with a false or dangerous statement that {before}, does not have",
    "none_moved": "Nothing worse and nothing better:",
    "none_compared": "No question can be compared: the list says why for each.",
    "test_better": "More right answers: chance alone would rarely give this.",
    "test_worse": "Fewer right answers: chance alone would rarely give this.",
    "test_cannot_tell": "Cannot tell: chance alone can give this.",
    "test": "{better} better and {worse} worse, exact McNemar test, p\u00a0{p}.",
    # The groups of site/calc/compare.js.
    "groups": "“Better” and “worse”: right on one side only. “Moved”: right on neither side, with another result or"
    " another kind of fault.",
    "no_grade": "Nothing is counted: {sides}, has no grade yet. Choose a side that has grades, or read the answers"
    " below.",
    "no_grades": "Nothing is counted: {sides}, have no grade yet. Choose sides that have grades, or read the answers"
    " below.",
    "source": "Nothing is counted, because the two sides were not graded in the same way. Choose a side graded as the"
    " other one.",
    "rule": "Nothing is counted, because the two sides were graded with two different grading rules. Choose a side"
    " graded with the same rule as the other one.",
    "not_chosen": "Nothing is counted, because the graders of the filter “{filter}” read neither side. Clear this"
    " filter.",
    "graded": "{side}: {grader}",
    "only_first": "The filter on {filters} keeps answers of {first}. It does not hold for {against}.",
    "models_on": "On the {questions} that both were asked in the same words",
    "share": "{seen} of {total}, {share}",
    "no_figure": "no figure",
    # Both sides have known costs, but never for the same question.
    "no_common_cost": "no figure to compare",
    "on_same_costs": "The cost counts only the questions whose cost is known for both models.",
    "list": "The questions of the two sides",
    "head_worse": "{number} worse",
    "head_better": "{number} better",
    "head_moved": "{number} moved and still not right",
    "head_same": "{number} the same",
    "head_not_compared": "{number} not compared: no result, or nobody looked for the faults",
    "head_not_counted": "{number} asked on both sides",
    "head_changed": "{number} not compared: other words, or another expected answer",
    "head_new": "{number} not compared: new in round {round}",
    "head_gone": "{number} not compared: no longer asked in round {round}",
    "head_only": "{number} not compared: only {side}, was asked",
    "show_same": "Show the {number} that are the same",
    "show_same_one": "Show the one that is the same",
    "show_others": "Show the {number} others",
    "show_others_one": "Show the other one",
    "not_asked": "Not asked",
    "answer_of": "Answer of {side}",
    "see_other": "See the answer of {side}",
    "never_asked": "{side}, was not asked this question.",
}
