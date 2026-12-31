"""The fixtures of the tests in a browser: the site on a free port, and a visitor."""

import threading

import pytest

from page_tests.visitor import Visitor
from results_page import make_site
from results_page.invented.answers import tell_answers


@pytest.fixture(scope="session")
def serve(tmp_path_factory):
    """A function that makes the site of this data file, serves it on a free port, and gives its address.

    to_grade: the answers that a person grades on the page noter.html, or none."""
    servers = []

    def serve_site(data, to_grade=None):
        site = tmp_path_factory.mktemp("site") / "site"
        make_site.make_site(site, data, to_grade=to_grade)
        make_site.add_charts_page(site)
        server = make_site.serve(site, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}/"

    yield serve_site
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="session")
def site(serve):
    """The address of the site with the invented rounds, and the invented answers to grade."""
    return serve(make_site.invented_data(), to_grade=tell_answers())


@pytest.fixture
def visit(page):
    """Opens a site as a visitor. After the test, any error of the console or request to another host fails it."""
    visitors = []

    def visit_site(base, kind=Visitor):
        visitors.append(kind(page, base))
        return visitors[-1]

    yield visit_site
    # Playwright gives the events of the page to Python only during one of its calls: a fault that comes after the last
    # call would be missed. The docs discourage this state in place of assertions; here it only lets late events
    # arrive. It comes once per load of the page, so a late fault is seen only in a test that is short after it.
    page.wait_for_load_state("networkidle")
    assert [fault for visitor in visitors for fault in visitor.faults] == []


def pytest_collection_modifyitems(config, items):
    """Only the tests marked `webkit` run in WebKit: the browsers of iPhones use it, and it costs time."""
    out = [item for item in items if is_webkit(item) and not item.get_closest_marker("webkit")]
    items[:] = [item for item in items if item not in out]
    config.hook.pytest_deselected(items=out)


def is_webkit(item):
    """True for a test that the browser option runs in WebKit."""
    return "callspec" in vars(item) and item.callspec.params.get("browser_name") == "webkit"
