"""The two limits of weight of the page: the opening and the chart library."""

import pytest

from results_page import weights


def make_files(root, sizes):
    for name, size in sizes.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"x" * size)


@pytest.mark.parametrize(
    ("site", "fonts", "said"),
    [
        pytest.param({"main.js": 250_000}, {"a.woff2": 50_000}, [], id="the opening is at its limit"),
        pytest.param({"main.js": 250_000, "a.css": 1}, {"a.woff2": 50_000}, ["weighs 300001"], id="one byte over"),
        pytest.param(
            {"parts/picture.png": 300_000, "main.js": 5, "a.css": 5},
            {},
            ["parts/picture.png"],
            id="names the biggest file",
        ),
        pytest.param({"main.js": 1_000, "data.json": 5_000_000}, {}, [], id="data.json is not in the opening"),
        pytest.param({"main.js": 1_000, "charts/line.json": 400_000}, {}, [], id="the charts are not in the opening"),
        pytest.param({"vendor/vega.js": 950_000}, {}, [], id="the library is at its limit"),
        pytest.param({"vendor/vega.js": 950_001}, {}, ["chart library weighs 950001"], id="the library, one byte over"),
        pytest.param({"vendor/vega.js": 950_001, "main.js": 300_001}, {}, ["opening", "library"], id="both are over"),
    ],
)
def test_a_limit_that_is_broken_is_named_and_one_that_is_kept_is_not(tmp_path, site, fonts, said):
    make_files(tmp_path / "site", site)
    make_files(tmp_path / "fonts", fonts)
    problems = weights.weigh(tmp_path / "site", tmp_path / "fonts")
    assert len(problems) == len(said)
    assert all(word in problem for word, problem in zip(said, problems, strict=True))
