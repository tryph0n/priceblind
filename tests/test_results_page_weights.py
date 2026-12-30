"""The two limits of weight of the page: the opening and the chart library."""

import pytest

from results_page import weights

PAGE = '<link rel="stylesheet" href="a.css"><script type="module" src="main.js"></script>'


def make_files(root, files):
    """Each file from its text, or from its size."""
    for name, held in files.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(held if isinstance(held, str) else "x" * held, encoding="utf-8")


def make_site(root, **sizes):
    """A site whose page loads a.css and main.js, with each of these files at its size, or empty."""
    make_files(root, {"index.html": PAGE, "a.css": 0, "main.js": 0} | sizes)


@pytest.mark.parametrize(
    ("over", "library", "said"),
    [
        pytest.param(0, 950_000, [], id="both are at their limit"),
        pytest.param(
            1,
            950_000,
            ["weighs 300001 bytes, over the limit of 300000. Its biggest file is main.js"],
            id="the opening is one byte over",
        ),
        pytest.param(0, 950_001, ["chart library weighs 950001"], id="the library is one byte over"),
        pytest.param(1, 950_001, ["opening", "library"], id="both are over"),
    ],
)
def test_a_limit_that_is_broken_is_named_and_one_that_is_kept_is_not(tmp_path, over, library, said):
    make_site(tmp_path / "site", **{"a.css": 50_000, "main.js": 200_000 - len(PAGE) + over, "vendor/vega.js": library})
    make_files(tmp_path / "fonts", {"a.woff2": 50_000})
    problems = weights.weigh(tmp_path / "site", tmp_path / "fonts")
    assert len(problems) == len(said)
    assert all(word in problem for word, problem in zip(said, problems, strict=True))


def test_the_opening_is_what_the_page_names_and_imports_at_once_and_nothing_that_comes_later(tmp_path):
    imports = 'import { a } from "./parts/a.js";\nimport {\n  b,\n} from "./parts/b.js";\n'
    later = '/** @typedef {import("../type.js").Type} Type */\nconst load = () => import("./later.js");\n'
    texts = {"main.js": imports, "parts/a.js": later, "parts/b.js": 'export { a } from "./a.js";\n'}
    left_out = dict.fromkeys(["data.json", "README.md", "type.js", "parts/later.js", "charts/lines.json"], 1)
    make_site(tmp_path, **texts, **left_out)
    opening = {str(file.relative_to(tmp_path)) for file in weights.list_opening(tmp_path)}
    assert opening == {"index.html", "a.css", "main.js", "parts/a.js", "parts/b.js"}
