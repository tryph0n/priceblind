"""The tab Data."""

from benchmarks.credit import AUTHOR, DATASET, PROVISIONAL, TITLE, WARNING

WORDS = {
    "title": "Data",
    "lead": "Everything that is needed to study these results without this page.",
    "name": f"{DATASET}, on Hugging Face",
    "open": "Open the dataset",
    "columns": "Meaning of each column",
    "records": "Full record of each run",
    "rule": "Rule of the graders",
    "code": "Code of the tests",
    "new_tab": "Each link opens in a new tab.",
    "version": "Version shown here",
    "commit": "Commit {commit}",
    "local": "These tables are on the machine that made this page. They are in no version of the dataset.",
    "licence": "Licence",
    "licence_covers": "CC BY 4.0 for the questions, the expected answers, the grades given by a person and the"
    " measures.",
    "licence_not": "No licence on what an AI model wrote: the answers, and the grades given by an AI model.",
    "licence_text": "Text of the licence",
    "credit": "Credit",
    "credit_to": f"Name the source as {AUTHOR}, with a link to the dataset. Say if a figure comes from"
    " provisional grades.",
    "cite": "To cite it",
    "reference": f"{AUTHOR}. {TITLE}. Dataset {DATASET}, version {{commit}}. Hugging Face. {{address}}",
    "no_reference": "Only a version of the dataset can be cited.",
    "files": "Three files",
    "warning": WARNING,
    "file": "File",
    "rows": "Rows",
    "one_row": "One row is",
    "joined_by": "Joined by",
    "row_of_runs": "One model asked in one shop: its options, its prices, the program and the catalogue",
    "row_of_answers": "One try of one question in a run: its words, the expected answer, what the customer read, what"
    " the program removed, the cost, the wait and the grade",
    "row_of_grades": "What one person said of one answer",
    "join_of_runs": "with answers",
    "join_of_answers": "with runs",
    "join_of_grades": "with answers",
    "load": "Load them",
    "language": "Language of the code",
    "python": "Python",
    "sql": "SQL",
    "needs": "It needs DuckDB, a free program that reads these files, and no key.",
    "folder": "It needs DuckDB, a free program that reads these files. Run it in the folder that holds the folder"
    " tables.",
    "prints": "What it prints",
    "prints_final": "It reads the final grades. A run that has none shows 0 in graded.",
    "prints_provisional": "It reads the provisional grades: an AI model gave them, and nobody checked them.",
    "method": "How each figure is made",
    "reads": "Read in answers.parquet:",
    "right": "An answer is right when it is full, with no false or dangerous statement, and not cut. One that never"
    " came is not right.",
    "not_known": "A question with no grade, no cost or no wait is left out of the figures that need it.",
    "tries": "For the faults, the page counts each model that it shows the same number of times, with the second try"
    " after a failure: a model asked more often would else have more faults.",
    "same": "A line over the rounds counts only the questions that can be compared between its rounds, unless you"
    " choose all the questions. A question cannot be compared when one of these rounds did not ask it, or asked it in"
    " other words or with another expected answer, or, for a line or a filter on the kind of question, gave it another"
    " kind. For a figure that needs grades, its shop must also have grades from the same source in each of them. A"
    " round where the line has no question, or no such grade, takes no question away. The list of Answers follows the"
    " same rule, with the other rounds of its model.",
    "compare": "Two rounds, or two models, are compared question by question, with the exact McNemar test.",
    "range": "The range of a share is its Wilson interval at 95%.",
    "few": "With fewer than {few} questions, a share is written as two numbers and not as a percentage. With fewer than"
    " {fewest}, a chart has no point; along the shops, a point needs {few}.",
    "limits": "What the figures do not say",
    "graders": "Who graded: {graders}.",
    "no_graders": "Nobody graded these answers.",
    "provisional": PROVISIONAL,
    "invented": "The shops, their products and their prices are invented.",
    "precision": "With {questions} questions, as in the last round, a share is known to about {points} points up"
    " or down. With fewer questions, as for one shop or under a filter, it is known less well.",
    "two_ways": "A model can answer one question in two ways, so one changed answer does not prove that it got worse.",
    "danger": "A dangerous answer can come from the question or from the settings, and not only from the model.",
    "chance": "Whoever tries many filters will find a difference by chance. Choose the question before the filter.",
    "same_name": "A provider can change a model and keep its name.",
    "unchecked": "An answer whose safety check failed is in the total. It is not counted as one where a sentence was"
    " removed.",
    "languages": "The questions of the last round are in {languages}. The figures say nothing of another language.",
    "left_out": "Runs left out of the figures",
    "none_left_out": "None: the figures count each run of the files.",
    "left_out_run": "{model}, {shop}, {day}. {reason}",
    "by_hand": "Grade the answers by hand (in French)",
}
