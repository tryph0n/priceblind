import struct
import subprocess
import zlib
from urllib.parse import quote

import pytest

from tests.diagrams import FOLDER, INDEX, ROOT, Entry, find_problems, find_touched

SOURCE = b"<mxGraphModel><root/></mxGraphModel>"
ENTRY = """### `map`

- **Shown on:** [guide.md](../../guide.md#map)
- **Code:** [`shop.py`](../../code/shop.py),
  [`web/`](../../code/web/)
"""


def make_png(source):
    body = b"mxGraphModel\0\0" + zlib.compress(quote(source).encode())
    chunks = [(b"IHDR", bytes(13)), (b"zTXt", body), (b"IEND", b"")]
    return b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I4s", len(b), k) + b + bytes(4) for k, b in chunks)


@pytest.fixture
def root(tmp_path):
    """A repository with one diagram, and nothing wrong."""
    subprocess.run(["git", "init", "--quiet", tmp_path], check=True)
    for path, content in {
        INDEX: ENTRY.encode(),
        f"{FOLDER}/map.drawio": SOURCE,
        f"{FOLDER}/map.drawio.png": make_png(SOURCE),
        "guide.md": b"![Map](docs/diagrams/map.drawio.png)",
        "other.html": b"",
        "code/shop.py": b"",
        "code/web/chat.js": b"",
    }.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_bytes(content)
    return tmp_path


def test_the_diagrams_of_this_repository_agree_with_their_index_and_with_the_pages():
    assert list((ROOT / FOLDER).glob("*.drawio"))
    assert find_problems(ROOT) == []


@pytest.mark.parametrize(
    ("path", "content", "problems"),
    [
        pytest.param("guide.md", None, ["map: guide.md does not exist"], id="page missing"),
        pytest.param("guide.md", b"", ["map: guide.md does not show it"], id="page without the diagram"),
        pytest.param(
            "other.html",
            b'<img src="diagrams/map.drawio.png">',
            ["map: other.html shows it, and the index does not say so"],
            id="page not listed",
        ),
        pytest.param("code/shop.py", None, ["map: code/shop.py does not exist"], id="code missing"),
        pytest.param(f"{FOLDER}/map.drawio", None, ["map: map.drawio is missing"], id="no source"),
        pytest.param(f"{FOLDER}/map.drawio.png", None, ["map: map.drawio.png is missing"], id="no PNG"),
        pytest.param(
            f"{FOLDER}/map.drawio.png",
            make_png(b"<mxGraphModel/>"),
            ["map: the PNG does not come from this source, export it again"],
            id="PNG of an older source",
        ),
        pytest.param(
            f"{FOLDER}/map.drawio.png",
            b"\x89PNG\r\n\x1a\n",
            ["map: the PNG does not come from this source, export it again"],
            id="PNG without its source",
        ),
        pytest.param(
            INDEX,
            ENTRY.replace("#map)", "#map) (planned)").encode(),
            ["map: guide.md shows it, remove (planned)"],
            id="planned and already shown",
        ),
        pytest.param(
            INDEX,
            b"",
            ["map: not in the index", "map: guide.md shows it, and the index does not say so"],
            id="not in the index",
        ),
        pytest.param(INDEX, ENTRY.split("- **Code")[0].encode(), ["map: the index names no code"], id="no code"),
    ],
)
def test_one_fault_is_named(root, path, content, problems):
    assert find_problems(root) == []
    if content is None:
        (root / path).unlink()
    else:
        (root / path).write_bytes(content)
    assert find_problems(root) == problems


def test_a_source_that_was_cut_is_named_even_when_its_png_holds_the_same_text(root):
    (root / FOLDER / "map.drawio").write_bytes(SOURCE[:20])
    (root / FOLDER / "map.drawio.png").write_bytes(make_png(SOURCE[:20]))
    [problem] = find_problems(root)
    assert problem.startswith("map: the source is broken")


def test_a_planned_page_that_does_not_show_the_diagram_yet_is_accepted(root):
    (root / INDEX).write_text(ENTRY.replace("#map)", "#map) (planned)"))
    (root / "guide.md").write_text("")
    assert find_problems(root) == []


def test_a_changed_file_touches_the_diagrams_that_name_it_or_its_folder():
    index = {"map": Entry({}, ["code/shop.py", "code/web/"]), "chain": Entry({}, ["code/shop"])}
    assert find_touched(index, ["code/shop.py", "code/web/chat.js", "code/webs.py"]) == {
        "map": ["code/shop.py", "code/web/chat.js"]
    }
