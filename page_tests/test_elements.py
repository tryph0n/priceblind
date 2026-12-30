"""An element of the page is never made of what does not exist: the browser would write the word "undefined"."""

import pytest
from playwright.sync_api import Error


@pytest.mark.parametrize("made", ["el('p', {}, undefined)", "el('p', { title: null }, 'text')"])
def test_an_element_with_a_child_or_an_attribute_that_does_not_exist_is_an_error(site, visit, made):
    visitor = visit(site)
    visitor.open()

    with pytest.raises(Error, match="An element p gets an attribute or a child that does not exist"):
        visitor.page.evaluate(f"import('/parts/dom.js').then(({{ el }}) => {made})")
