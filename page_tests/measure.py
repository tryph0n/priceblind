"""Measures the times of the page in Chromium, and prints each one beside its limit. Its result goes in a pull request.

uv run --group page python -m page_tests.measure

No test runs it: a machine of the CI is slower on some days, and a test that fails by chance is soon ignored. Each time
is the middle of 5 runs, each in a new browser with an empty cache. The browser slows the line and the processor. The
load of the machine is printed too, because a busy machine gives longer times.
"""

import json
import os
import random
import statistics
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright

from page_tests.visitor import ChartsVisitor, Visitor
from results_page import make_site
from results_page.data import make_data, write_json
from results_page.invented.rows import a_run, an_answer
from results_page.invented.story import grade

RUNS = 5
LINE = {"offline": False, "latency": 40, "downloadThroughput": 10e6 / 8, "uploadThroughput": 5e6 / 8}  # bytes a second
DESK, PHONE = 1, 4  # how many times slower the processor is made
WINDOW = {"width": 1280, "height": 900}
# The limits in ms, from "Light, quick, and right at each width" in issue 18. From a click to the new chart, a desk has
# 200 ms: 120 for the drawing and 80 for the counts. For a phone, only the limit of the two together is given.
OPENING_LIMIT = 1000
FIRST_CHART_LIMIT = 1500
DRAWING_LIMITS = {DESK: 120, PHONE: 500}
TICK_LIMITS = {DESK: 100, PHONE: 500}  # from "Explore: the chart and the chosen point" in issue 19
# From the start of the page, or from the change of a list, until the browser has drawn what matches the selector.
WATCH = """selector => {
    let start = 0;
    addEventListener("change", event => { start = event.timeStamp; }, { capture: true, once: true });
    window.shown = new Promise(resolve => new MutationObserver((_, observer) => {
        if (!document.querySelector(selector)) return;
        observer.disconnect();
        requestAnimationFrame(() => setTimeout(() => resolve(performance.now() - start)));
    }).observe(document, { attributes: true, childList: true, subtree: true }));
}"""
READ_DATA = """async () => {
    const text = await (await fetch("data.json")).text();
    const start = performance.now();
    JSON.parse(text);
    return performance.now() - start;
}"""

MODELS = 4
ROUNDS = 30
SHOPS = {"garden": 60, "bicycles": 25, "stationery": 12, "tea": 31, "lamps": 44}  # the questions of each one
SECOND_TRIES = 80
SENTENCE = "INVENTED sentence of an answer, which says what the shop sells. "  # 3 of them: as long as a real answer


def make_many_answers():
    """The data file of 4 models, 30 rounds and 20,720 answers, always the same ones. All is invented."""
    luck, runs, answers = random.Random(18), [], []
    for number in range(ROUNDS):
        for model in range(MODELS):
            for shop, size in SHOPS.items():
                run_id = f"{number}-{model}-{shop}"
                program = {"program_sha256": f"{number:064x}", "program_commit": f"{number:040x}"}
                runs.append(a_run(run_id, number, model_id=f"INVENTED/{model}", shop_id=f"INVENTED_{shop}", **program))
                answers += [answer_question(luck, f"Q{index}", run_id) for index in range(size)]
    for answer in luck.sample(answers, SECOND_TRIES):
        answers.append(answer | {"attempt": 2})
    return make_data(runs, answers, None, is_invented=True, grades=0)


def answer_question(luck, question_id, run_id):
    """An answer with its grade, as long as those of the real rounds."""
    facts = {"screen": SENTENCE * 3, "cost_usd": luck.uniform(0.001, 0.01), "wait_seconds": luck.uniform(1, 20)}
    return an_answer(question_id, run_id, **facts, **grade(luck, "both", "r", (0, 1, 2, 2, 2)))


@contextmanager
def serve_site(data):
    """The address of the site of this data file, with the small page of the charts."""
    with tempfile.TemporaryDirectory(prefix="results-page-measure-") as folder:
        site = Path(folder, "site")
        make_site.make_site(site, data)
        make_site.add_charts_page(site)
        with make_site.serve(site, 0) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            yield f"http://127.0.0.1:{server.server_port}/"
            server.shutdown()


@contextmanager
def open_browser(playwright, slower, line=None):
    """A page of a new browser, on a processor made `slower` times slower, and on this line."""
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport=WINDOW)
    tools = page.context.new_cdp_session(page)
    tools.send("Emulation.setCPUThrottlingRate", {"rate": slower})
    if line:
        tools.send("Network.enable")
        tools.send("Network.emulateNetworkConditions", line)
    yield page
    browser.close()


def time_opening(page, base, address, selector):
    """The ms from the start of the page at this address until what matches the selector is drawn."""
    page.add_init_script(f"({WATCH})({json.dumps(selector)})")
    page.goto(base + address)
    shown = page.evaluate("window.shown")
    page.wait_for_load_state("networkidle")  # a browser that closes during a load makes the server print an error
    return shown


def time_drawing(page, base):
    """The ms from the choice of a fourth model over 30 rounds until its line is drawn.

    The small page draws its chart along the shops for the same choice, so this is the time of the two.
    """
    visitor = ChartsVisitor(page, base)
    visitor.open_charts(models=MODELS - 1, rounds=ROUNDS)
    page.evaluate(WATCH, f'#lines [aria-label^="Invented shares of {MODELS} models over {ROUNDS} rounds"]')
    visitor.choose(models=MODELS)
    return page.evaluate("window.shown")


def time_tick(page, base):
    """The ms from the tick of the last model in Explore, with all its rounds, until its line and its box are drawn."""
    *first, last = [f"INVENTED/{model}" for model in range(MODELS)]
    visitor = Visitor(page, base)
    visitor.open("#explore?" + "&".join(f"models={quote(name, safe='')}" for name in first))
    expect(page.locator(f'.lines [aria-label*="Shown: {first[-1]}"]')).to_be_visible()
    page.evaluate(WATCH, f'.lines [aria-label*="Shown: {last}"]')
    visitor.pick(last)
    return page.evaluate("window.shown")


def time_reading(page, base):
    """The ms that the page takes to read the text of data.json, once it is there."""
    Visitor(page, base).open()
    return page.evaluate(READ_DATA)


def show(name, limit, times):
    """Print the middle of these times, their range and their limit."""
    middle = statistics.median(times)
    verdict = "no limit" if limit is None else f"limit {limit} ms" + (", BROKEN" if middle > limit else "")
    print(f"{name}: {middle:.0f} ms ({min(times):.0f} to {max(times):.0f}), {verdict}", flush=True)


def main():
    """Print each time beside its limit."""
    many = make_many_answers()
    print(f"Load of the machine: {os.getloadavg()[0]:.1f}, for {os.cpu_count()} processors")
    with sync_playwright() as playwright, serve_site(make_site.invented_data()) as base, serve_site(many) as heavy:

        def repeat(slower, line, measure, *given):
            times = []
            for _ in range(RUNS):
                with open_browser(playwright, slower, line) as page:
                    times.append(measure(page, *given))
            return times

        first_chart = ("invented/charts.html", '#lines [aria-label^="Invented shares"]')
        show("The opening", OPENING_LIMIT, repeat(DESK, LINE, time_opening, base, "", "main h1"))
        show("The first chart", FIRST_CHART_LIMIT, repeat(DESK, LINE, time_opening, base, *first_chart))
        for name, slower in (("desk", DESK), ("phone", PHONE)):
            drawing = repeat(slower, None, time_drawing, base)
            show(f"The drawing after a change, on a {name}", DRAWING_LIMITS[slower], drawing)
        for name, slower in (("desk", DESK), ("phone", PHONE)):
            ticks = repeat(slower, None, time_tick, heavy)
            show(f"A tick in Explore with the many answers, on a {name}", TICK_LIMITS[slower], ticks)
        weight = len(write_json(many).encode()) / 1e6
        print(
            f"{len(many['rounds'])} rounds and {len(many['answers']['run'])} answers: data.json weighs {weight:.1f} MB"
        )
        for name, slower in (("desk", DESK), ("phone", PHONE)):
            show(f"To read this file, on a {name}", None, repeat(slower, None, time_reading, heavy))
        show("The opening with this file", None, repeat(DESK, LINE, time_opening, heavy, "", "main h1"))
    print(f"Load of the machine: {os.getloadavg()[0]:.1f}")


if __name__ == "__main__":
    main()
