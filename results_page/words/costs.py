"""What each round cost and gave for this price, side by side: the table of Explore under the box of the point."""

WORDS = {
    "title": "What each round cost, side by side",
    "title_efforts": "What each effort costs, side by side",
    # What the figures count, before the table.
    "same_questions": "On the {questions} that all these rounds asked in the same words, so the figures here can differ"
    " from those of the chart.",
    "same_question": "On the only question that all these rounds asked in the same words, so the figures here can"
    " differ from those of the chart.",
    "no_question": "These rounds have no question in common: choose others with the filter Round.",
    "few": "So few questions decide nothing: one answer more or less can change the order.",
    "first_time": "Where a round asked them several times, only the first time counts.",
    "first_times": "Where a round asked them more often, only the first {series} times count.",
    "all_series": "Each question was asked {series} times: the costs and the wait count them all, the right answers"
    " only the first.",
    "second_tries": "The cost of these questions also counts the second tries, which the other figures leave out.",
    # Why the chart can give another cost for the same questions.
    "on_same_costs": "The cost of 1,000 questions here counts only those whose cost is known in every row that has one."
    " The chart leaves a question out only of the round where its cost is missing.",
    # A ticked model that some of the rounds in the table did not ask, or not with what the filters keep.
    "no_row": "{model} has no answer here in {places}.",
    "left_out_one": "1 older round is not here. The filter Round can bring it back.",
    "left_out": "{number} older rounds are not here. The filter Round can bring them back.",
    "other_graders": "Not all were graded in the same way, so not all the right answers can be compared.",
    "other_rule": "Not all were graded with the same grading rule, so not all the right answers can be compared.",
    # The heads. Those of the figures are the names of their measures.
    "effort": "Effort",
    "of_round": "Round",
    "bill": "Cost of these questions",
    "against": "Compared with the cheapest",
    # Under the name of a row.
    "name_round": "Round {number}",
    "place": "{place}, {day}",
    "same_effort": "effort: {effort}",
    # The cost of the round.
    "not_known": "not known",
    "at_least": "at least {cost}",
    "unknown_one": "1 try has no known cost",
    "unknown": "{number} tries have no known cost",
    "partial_one": "1 failed try can have cost more",
    "partial": "{number} failed tries can have cost more",
    # Under the other figures.
    "of_questions": "on {total} of the {questions}",
    "not_graded": "{number} not graded",
    "none_graded": "not graded",
    "failed": "{number} failed, so wrong",
    # Who graded: a word for each `graded_by` of a source.
    "by_persons": "graded by persons",
    "by_graders": "graded by two AI graders",
    "by_both": "graded by two AI graders and by persons",
    "by_provisional": "graded by one AI alone, {grader}",
    # Compared with the cheapest one.
    "cheapest": "The cheapest",
    "cheapest_known": "The cheapest of those known",
    "times": "{times} times the cost",
    "same_cost": "About the same cost",
    # When some costs are not known, on which questions it is calculated.
    "on_known": "on the {number} questions with a known cost in each round",
    "on_known_one": "on the only question with a known cost in each round",
    "not_compared": "not compared",
    "none_known": "no question with a known cost in each round",
    "dearer": "More than the cheapest, which is free",
    # {number} of the {graded} questions with a grade on both sides. The rule: `weigh` of site/calc/compare.js.
    "better": "{number} more right of {graded}: chance alone would rarely give this",
    "worse": "{number} fewer right of {graded}: chance alone would rarely give this",
    "better_by_chance": "{number} more right of {graded}: chance alone can give this",
    "worse_by_chance": "{number} fewer right of {graded}: chance alone can give this",
    "as_many": "as many right, of {graded}",
    "none_on_both": "no question graded on both sides",
    "other_way": "right answers not compared: graded in another way",
}
