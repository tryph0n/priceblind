"""What the page says when a link asks for something that it cannot show. The rest of the view stays.

`settle` and `read` in site/state/ choose the sentence by its name. No sentence repeats the unknown text: a stranger can
have written the link.
"""

WORDS = {
    "tab": "This link names a page that does not exist. Here is the first one.",
    "measure": "This link names a measure that is not in the data. Here is the first one.",
    "way": "This link names a way to draw the chart that does not exist. Here is the usual one.",
    "same_way": "The lines and the axis cannot show the same thing. Here is one line for each {line}, {along}.",
    "model": "This link names a model that is not in the data.",
    "most_models": "{most} models at most: here are the first {most} of this link.",
    "round": "This link names a round that is not in the data.",
    "not_asked": "This model was not asked in the round of this link.",
    "other_rounds": "The round of this link is not one of the rounds that it chose for the questions. "
    "That choice is left out.",
    "series": "The number of series of this link does not go with its model and its round.",
    "value": "This link names a value that is not in the data, for the filter {filter}.",
    "one_value": "The filter {filter} takes one value at a time. Here is the first one.",
    "point": "This link names a point that is not on the chart.",
    "against": "The other side of the comparison in this link is not in the data.",
    "answer": "This link names an answer that is not in the data.",
    "choice": "This link holds a choice that this page does not know.",
}
