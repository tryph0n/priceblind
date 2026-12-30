"""Journey 11, first half: a data file that the page cannot use gives its sentence, never an empty page."""

from results_page import make_site
from results_page.fields import FORMAT


def test_a_data_file_of_another_format_gives_its_sentence(serve, visit):
    visitor = visit(serve(make_site.invented_data() | {"format": FORMAT + 1}))

    visitor.open()

    assert visitor.read_problem() == "This page and its data do not go together. Reload the page."
