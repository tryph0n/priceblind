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
from itertools import accumulate
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright

from page_tests.visitor import ChartsVisitor, Visitor
from results_page import check_site, make_site
from results_page.data import make_data
from results_page.invented.answers import tell_answers
from results_page.invented.rows import a_run, an_answer
from results_page.invented.story import grade

RUNS = 5
LINE = {"offline": False, "latency": 40, "downloadThroughput": 10e6 / 8, "uploadThroughput": 5e6 / 8}  # bytes a second
DESK, PHONE = 1, 4  # how many times slower the processor is made
DEVICES = {"desk": DESK, "phone": PHONE}
WINDOW = {"width": 1280, "height": 900}
# The limits in ms, from "Light, quick, and right at each width" in issue 18. From a click to the new chart, a desk has
# 200 ms: 120 for the drawing and 80 for the counts. For a phone, only the limit of the two together is given.
OPENING_LIMIT = 1000
FIRST_CHART_LIMIT = 1500
TO_GRADE_LIMIT = 500  # from the weight that results_page/weights.py gives the page to grade
DRAWING_LIMITS = {DESK: 120, PHONE: 500}
TICK_LIMITS = {DESK: 100, PHONE: 500}  # from "Explore: the chart and the chosen point" in issue 19
FIRST_CHART = ("#explore?models=INVENTED%2F0", '.lines [aria-label*="Shown: INVENTED/0"]')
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
# What the page does with its data file once the line gave it: to read it, then to prepare it for the calculations.
READ_DATA = """async () => {
    const [{ loadData }, { openData }] = await Promise.all([import("./data/load.js"), import("./data/opened.js")]);
    let start;
    const { data } = await loadData(async address => {
        const body = await (await fetch(address)).arrayBuffer();
        start = performance.now();
        return new Response(body);
    });
    const read = performance.now();
    openData(data);
    return [read - start, performance.now() - read];
}"""

MODELS = 4
ROUNDS = 30
TO_GRADE = 100  # the answers of a set that a person grades
SOME_ROUNDS = (1, 3, 10, ROUNDS)
SHOPS = {"garden": 60, "bicycles": 68, "stationery": 32, "tea": 31, "lamps": 44}  # the questions of each one
SECOND_TRIES = 80
# A real answer has about 310 bytes, and gzip makes the answers of a round 3.6 times smaller. Words that nobody wrote,
# where a few come often as in a language, give the same two figures. One sentence for all would weigh nothing.
DIFFERENT_WORDS = 1000
WORDS_OF_AN_ANSWER = 52


def make_many_answers(rounds):
    """The data file of 4 models over these rounds, always the same one. 30 rounds: 28,280 answers. All is invented."""
    luck, runs, answers = random.Random(18), [], []
    words = make_words(luck)
    for number in range(rounds):
        for model in range(MODELS):
            for shop, size in SHOPS.items():
                run_id = f"{number}-{model}-{shop}"
                program = {"program_sha256": f"{number:064x}", "program_commit": f"{number:040x}"}
                runs.append(a_run(run_id, number, model_id=f"INVENTED/{model}", shop_id=f"INVENTED_{shop}", **program))
                answers += [answer_question(luck, words, f"Q{index}", run_id) for index in range(size)]
    for answer in luck.sample(answers, SECOND_TRIES):
        answers.append(answer | {"attempt": 2})
    return make_data(runs, answers, None, is_invented=True, grades=0)


def make_words(luck):
    """Invented words of one to four syllables, the most frequent first."""
    syllables = [first + second for first in "bcdfglmnprstv" for second in "aeiou"]
    return ["".join(luck.choices(syllables, k=luck.randint(1, 4))) for _ in range(DIFFERENT_WORDS)]


def answer_question(luck, words, question_id, run_id):
    """An answer with its grade, as long as those of the real rounds, and with as many digits."""
    often = list(accumulate(1 / place for place in range(1, len(words) + 1)))
    facts = {
        "screen": " ".join(["INVENTED", *luck.choices(words, cum_weights=often, k=WORDS_OF_AN_ANSWER)]),
        "cost_usd": round(luck.uniform(0.001, 0.01), 7),
        "wait_seconds": round(luck.uniform(1, 20), 3),
    }
    return an_answer(question_id, run_id, **facts, **grade(luck, "both", "r", (0, 1, 2, 2, 2)))


def make_many_to_grade():
    """The file of a whole set to grade: the invented answers, again and again."""
    told = tell_answers()
    answers = [told["answers"][index % len(told["answers"])] | {"number": index + 1} for index in range(TO_GRADE)]
    return told | {"answers": answers}


@contextmanager
def serve_site(data, to_grade=None):
    """The address of the site of this data file, with the small page of the charts, and the bytes of the file."""
    with tempfile.TemporaryDirectory(prefix="results-page-measure-") as folder:
        site = Path(folder, "site")
        make_site.make_site(site, data, to_grade=to_grade)
        make_site.add_charts_page(site)
        with make_site.serve(site, 0) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            yield f"http://127.0.0.1:{server.server_port}/", (site / check_site.DATA).stat().st_size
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
    return page.evaluate("window.shown")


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
    """The ms that the page takes to read the data file, once it is there, and then those to prepare it."""
    Visitor(page, base).open()
    return page.evaluate(READ_DATA)


def show(name, limit, times):
    """Print the middle of these times, their range and their limit."""
    middle = statistics.median(times)
    verdict = "no limit" if limit is None else f"limit {limit} ms" + (", BROKEN" if middle > limit else "")
    print(f"{name}: {middle:.0f} ms ({min(times):.0f} to {max(times):.0f}), {verdict}", flush=True)


def main():
    """Print each time beside its limit."""
    print(f"Load of the machine: {os.getloadavg()[0]:.1f}, for {os.cpu_count()} processors")
    with sync_playwright() as playwright:

        def repeat(slower, line, measure, *given):
            times = []
            for _ in range(RUNS):
                with open_browser(playwright, slower, line) as page:
                    times.append(measure(page, *given))
            return times

        with serve_site(make_site.invented_data(), make_many_to_grade()) as (base, _):
            for name, slower in DEVICES.items():
                drawing = repeat(slower, None, time_drawing, base)
                show(f"The drawing after a change, on a {name}", DRAWING_LIMITS[slower], drawing)
                grading = repeat(slower, LINE, time_opening, base, "noter.html", "main h1")
                show(f"The opening of the page to grade, on a {name}", TO_GRADE_LIMIT, grading)
        for rounds in SOME_ROUNDS:
            data = make_many_answers(rounds)
            with serve_site(data) as (base, size):
                print(f"\nRounds: {rounds}. Answers: {len(data['answers']['run'])}. Data file: {size} bytes")
                for name, slower in DEVICES.items():
                    opening = repeat(slower, LINE, time_opening, base, "", "main h1")
                    show(f"The opening, on a {name}", OPENING_LIMIT, opening)
                    chart = repeat(slower, LINE, time_opening, base, *FIRST_CHART)
                    show(f"The first chart, on a {name}", FIRST_CHART_LIMIT, chart)
                    reading, preparing = zip(*repeat(slower, None, time_reading, base), strict=True)
                    show(f"To read the data file, in this opening on a {name}", None, reading)
                    show(f"To prepare the data, in this opening on a {name}", None, preparing)
                if rounds == ROUNDS:
                    for name, slower in DEVICES.items():
                        ticks = repeat(slower, None, time_tick, base)
                        show(f"A tick in Explore, on a {name}", TICK_LIMITS[slower], ticks)
    print(f"\nLoad of the machine: {os.getloadavg()[0]:.1f}")


if __name__ == "__main__":
    main()
