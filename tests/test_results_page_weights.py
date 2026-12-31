"""The limits of weight of the page: the opening, what each tab adds, and the chart library."""

import re

import pytest

from results_page import check_code, weights

PAGE = (
    '<link rel="stylesheet" href="a.css"><link rel="preload" href="data.json.gz.txt" as="fetch">'
    '<script type="module" src="main.js"></script>'
)
TO_GRADE = '<link rel="preload" href="to-grade.json.gz.txt" as="fetch"><script type="module" src="noter.js"></script>'
ONE_TAB = '  data: { code: () => import("./data.js"), styles: ["../styles/data.css"] },\n'


# A second tab, as the formatter writes a long one, and a first one that can show it.
TWO_TABS = """import { a } from "../parts/a.js";
const LATER = {
  data: { code: () => import("./data.js"), styles: ["../styles/data.css"] },
  answers: {
    code: () => import("./answers.js"),
    styles: ["../styles/answers.css"],
  },
};
"""


def make_files(root, files):
    """Each file from its text, or from its size."""
    for name, held in files.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(held if isinstance(held, str) else "x" * held, encoding="utf-8")


def make_site(root, **sizes):
    """A site whose page loads a.css and main.js, with each of these files at its size, or empty."""
    pages = {"index.html": PAGE, "a.css": 0, "main.js": 0, "noter.html": TO_GRADE, "noter.js": 0}
    make_files(root, pages | {"vendor/vega.js": 0, weights.TABS: ONE_TAB} | sizes)


@pytest.mark.parametrize(
    ("file", "said"),
    [
        pytest.param(None, None, id="each part is at its limit"),
        pytest.param("main.js", "The opening: 300001 bytes, for a limit of 300000. OVER", id="the opening"),
        pytest.param("noter.js", "The page to grade: 300001 bytes, for a limit of 300000. OVER", id="another page"),
        pytest.param("screens/data.js", "The tab data: 150001 bytes, for a limit of 150000. OVER", id="a tab"),
        pytest.param(
            "vendor/vega.js", "The chart library: 650001 bytes, for a limit of 650000. OVER", id="the library"
        ),
    ],
)
def test_one_byte_over_a_limit_names_the_part_and_its_biggest_file(tmp_path, file, said):
    sizes = {"a.css": 50_000, "main.js": 200_000 - len(PAGE), "vendor/vega.js": 650_000}
    sizes |= {"styles/data.css": 50_000, "screens/data.js": 100_000, "noter.js": 250_000 - len(TO_GRADE)}
    make_site(tmp_path / "site", **{name: size + (name == file) for name, size in sizes.items()})
    make_files(tmp_path / "fonts", {"a.woff2": 50_000})
    parts = weights.weigh(tmp_path / "site", tmp_path / "fonts")
    assert [part.describe() for part in parts if part.is_over()] == (
        [f"{said}: its biggest file is {file}"] if said else []
    )


def test_the_opening_is_what_the_page_names_and_imports_at_once_and_nothing_that_comes_later(tmp_path):
    imports = 'import { a } from "./parts/a.js";\nimport {\n  b,\n} from "./parts/b.js";\n'
    later = '/** @typedef {import("../type.js").Type} Type */\nconst load = () => import("./later.js");\n'
    texts = {"main.js": imports, "parts/a.js": later, "parts/b.js": 'export { a } from "./a.js";\n'}
    left_out = dict.fromkeys(["data.json.gz.txt", "README.md", "type.js", "parts/later.js", "charts/lines.json"], 1)
    make_site(tmp_path, **texts, **left_out)
    opening = {str(file.relative_to(tmp_path)) for file in weights.list_opening(tmp_path)}
    assert opening == {"index.html", "a.css", "main.js", "parts/a.js", "parts/b.js"}


@pytest.mark.parametrize("page", ["index.html", weights.TO_GRADE_PAGE])
def test_the_page_asks_at_once_for_each_module_of_its_opening(page):
    """Else a module comes only after the one that imports it, and the opening waits for each of them in turn."""
    site = check_code.PAGE / "site"
    asked = re.findall(r'<link rel="modulepreload" href="([^"]+)">', (site / page).read_text(encoding="utf-8"))
    opening = {file.relative_to(site).as_posix() for file in weights.list_opening(site, page)}
    assert sorted(asked) == sorted(file for file in opening if file.endswith(".js"))


def test_each_tab_is_weighed_alone_when_one_can_show_the_other(tmp_path):
    texts = {
        "main.js": f'import {{ draw }} from "./{weights.TABS}";\n',
        weights.TABS: TWO_TABS,
        "screens/data.js": 'import { draw } from "./tab-content.js";\n',
    }
    others = dict.fromkeys(["parts/a.js", "screens/answers.js", "styles/data.css", "styles/answers.css"], 1)
    make_site(tmp_path, **texts, **others)
    added = {name: {file.name for file in files} for name, files in weights.list_tabs(tmp_path).items()}
    assert added == {"data": {"data.js", "data.css"}, "answers": {"answers.js", "answers.css"}}


def test_a_tab_adds_what_it_loads_when_it_opens_or_later_and_nothing_of_the_opening(tmp_path):
    texts = {
        "main.js": 'import { a } from "./parts/a.js";\n',
        "screens/data.js": 'import { a } from "../parts/a.js";\nimport { b } from "../parts/b.js";\n'
        '/** @typedef {import("../type.js").Type} Type */\nconst load = () => import("./later.js");\n',
        "screens/later.js": 'const STYLES = new URL("../styles/later.css", import.meta.url).href;\n',
    }
    others = dict.fromkeys(["parts/a.js", "parts/b.js", "styles/data.css", "styles/later.css", "type.js"], 1)
    make_site(tmp_path, **texts, **others)
    added = {name: {file.name for file in files} for name, files in weights.list_tabs(tmp_path).items()}
    assert added == {"data": {"data.js", "b.js", "later.js", "data.css", "later.css"}}
