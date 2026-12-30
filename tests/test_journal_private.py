import json
import os
import zipfile

import pytest

if "CI" not in os.environ:  # in the CI, a missing tool must fail and not hide these tests
    pytest.importorskip("inspect_ai", reason="needs: uv sync --group bench")

import test_bench_backup as sending
from inspect_ai.log import read_eval_log, write_eval_log
from test_bench_backup import SHOP_MAIL, rewrite

from benchmarks import logs
from benchmarks.stop import Stop
from journal import private

folder, answered, here = sending.folder, sending.answered, sending.here
published, run = sending.published, sending.run
SOMEBODY = "somebody@shop.fr"


@pytest.fixture
def site(folder, run):
    """A site with the public copy of one log, whose answers are given. Return its folder and the path of the log."""

    def write(*screens):
        log = run("morning", *screens)
        place = folder / "site/viewer/logs/morning" / log.name
        place.parent.mkdir(parents=True)
        place.write_bytes(logs.without_machine(log.read_bytes()))
        return folder / "site", place

    return write


def as_text(log):
    """The same log as the viewer holds it. Return its path."""
    text = log.with_suffix(".json")
    write_eval_log(read_eval_log(str(log)), str(text), format="json")
    log.unlink()
    return text


def keep(log):
    return log


IN_EACH_FORM = pytest.mark.parametrize("change", [keep, as_text], ids=["archive", "text"])


def refuse(site, folder):
    with pytest.raises(Stop) as stop:
        private.check_site(site, folder / "runs")
    assert "somebody" not in str(stop.value)
    return str(stop.value)


@IN_EACH_FORM
def test_a_site_that_shows_only_what_is_public_is_accepted(site, folder, change):
    place, log = site(f"Write to {SHOP_MAIL}.", "A drill.")
    change(log)
    (place / "viewer/logs/listing.json").write_text("{}", encoding="utf-8")
    (place / "index.html").write_text(f"<p>Write to {SHOP_MAIL}.</p>", encoding="utf-8")
    (place / "figures.js").write_bytes((private.SOURCE / "figures.js").read_bytes())
    (place / "data.json").write_text('{"cost_usd":[0.0012624000000000001,0.00033759999999999997]}', encoding="utf-8")
    (place / "viewer/assets").mkdir()
    (place / "viewer/assets/index.js").write_text('author = "author@library.org"', encoding="utf-8")
    private.check_site(place, folder / "runs")


@pytest.mark.parametrize(
    ("name", "text", "said"),
    [
        pytest.param("index.html", f"<p>{SOMEBODY}</p>", "index.html: it holds e-mail (in its text)", id="a-page"),
        pytest.param("data.json", json.dumps({"a": [SOMEBODY]}), "data.json: it holds e-mail", id="the-data"),
        pytest.param("photo.png", "", "photo.png: this kind of file is not known here", id="an-unknown-kind"),
        pytest.param(f"{SOMEBODY}.html", "", "a file whose name holds what must not be shown", id="a-name"),
    ],
)
def test_a_file_with_a_private_text_stops_the_site(tmp_path, name, text, said):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / name).write_text(text, encoding="utf-8")
    assert said in refuse(tmp_path / "site", tmp_path)


@IN_EACH_FORM
def test_a_log_with_a_private_text_stops_the_site(site, folder, change):
    place, log = site(f"Write to {SOMEBODY}.", "A drill.")
    log = change(log)
    assert f"viewer/logs/morning/{log.name}: it holds e-mail (in " in refuse(place, folder)


@IN_EACH_FORM
def test_a_log_that_is_not_a_public_copy_stops_the_site(site, run, folder, change):
    place, log = site("A drill.", "Bits.")
    log.write_bytes((folder / "runs/morning" / log.name).read_bytes())
    log = change(log)
    assert f"{log.name}: it describes the machine that asked" in refuse(place, folder)


def test_a_fact_on_the_machine_in_any_part_of_a_log_stops_the_site(site, folder):
    place, log = site("A drill.", "Bits.")
    rewrite(log)  # as a whole archive, that Python can add to
    with zipfile.ZipFile(log, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("new-place.json", json.dumps([{"deployment": {"country": "FR"}}]))
    assert f"{log.name}: it describes the machine that asked" in refuse(place, folder)


def test_a_fact_on_the_machine_that_inspect_does_not_know_in_a_log_kept_as_text_stops_the_site(site, folder):
    place, log = site("A drill.", "Bits.")
    log = as_text(log)
    held = json.loads(log.read_text(encoding="utf-8"))
    log.write_text(json.dumps(held | {"new_place": [{"deployment": {"country": "FR"}}]}), encoding="utf-8")
    assert f"{log.name}: it describes the machine that asked" in refuse(place, folder)
