"""Writes docs/modeles.js, the prices and the figures of the public calculator (docs/calculateur.html).

The page only multiplies and shows: each bill and each verdict is made here, by the functions of the report.
"""

import json
from pathlib import Path

from benchmarks import basis, figures, models
from benchmarks.stop import read, write_whole

PAGE = Path(__file__).resolve().parents[1] / "docs/modeles.js"
START = "const CALCULATOR = "


def write(settings, plan, month, garden, tested, withdrawn=()):
    """Put the new tests in the page, and bring the others up to date with models.toml.

    garden: the shop of the public figures. tested: what grade.py says of each model in each shop. What cannot be
    published leaves the old figures there. Figures leave when what they rest on has changed, or is one of the
    withdrawn runs.
    """
    before, limits, lines = read(PAGE, parse), basis.describe_limits(plan), []
    old = keep_figures(before, limits, settings, garden, withdrawn)
    for name in dict.fromkeys(one["runs"][0]["model"] for one in tested):
        if name not in settings["models"]:
            print(f"{name} is not in the calculator: it is not in models.toml any more")
    for name, block in settings["models"].items():
        asked = describe_call(block)  # a new label keeps the old figures
        tried = next((model["tried"] for model in old if model["asked"] == asked), None)
        for found in sorted(
            (one for one in tested if one["runs"][0]["model"] == name), key=lambda one: one["tested_on"]
        ):
            if problem := why_not(found, asked, tried, garden):
                print(f"{name} gets no new figures in the calculator: {problem}")
                if tried and not tried["broken"] and {*tried["rests_on"]["runs"]} <= {*found["rests_on"]["runs"]}:
                    tried = None
                    print(f"{name} loses the figures that it had there: they come from these runs")
            else:
                tried = describe(found)
        if tried:
            bill = figures.euros(tried, models.prices(block), settings["dollars_for_a_euro"], month, conversations=1000)
            tried = tried | {"euros_for_1000_people": round(bill, 3)}
        lines.append(
            {
                "label": block["label"],
                "asked": asked,
                "read": block["read"],
                "written": block["written"],
                "tried": tried,
            }
        )
    page = {
        "prices_read": settings["prices_read"],
        "dollars_for_a_euro": settings["dollars_for_a_euro"],
        "questions_for_a_person": month["questions"],
        "limits": limits,
        "models": lines,
    }
    # JavaScript and not JSON: the page must open from a folder, without a server.
    write_whole(
        PAGE,
        lambda draft: draft.write_text(
            "// Written by: uv run --group bench python -m benchmarks.grade --page\n"
            f"{START}{json.dumps(page, ensure_ascii=False, indent=2)};\n",
            encoding="utf-8",
        ),
    )
    print(f"Written: {PAGE}")


def parse(path):
    return json.loads(path.read_text(encoding="utf-8").split(START)[1].strip().removesuffix(";"))


def keep_figures(before, limits, settings, garden, withdrawn):
    """The models of the page whose figures still stand. The others are named, with the reason."""
    calls, kept = [describe_call(block) for block in settings["models"].values()], []
    for model in before["models"]:
        if not model["tried"]:
            continue
        if before["limits"] != limits:
            problem = "the limits in advice.toml have changed since its test"
        elif model["asked"] not in calls:
            problem = "models.toml has another model, address, api, options or timeout"
        else:
            problem = basis.why_outdated(model["tried"]["rests_on"], garden.questions, withdrawn)
        if problem:
            print(f"{model['label']} loses its figures in the calculator: {problem}")
        else:
            kept.append(model)
    return kept


def describe_call(block):
    return {
        "name": block["name"],
        "host": models.host(block),
        "api": models.find_api(block),
        "options": block["options"],
        "timeout": block.get("timeout"),
    }


def why_not(found, asked, tried, garden):
    """Why these figures cannot be published in the place of `tried`, those of the page. None: they can."""
    run = found["runs"][0]
    if (run["shop_source"], run["shop_id"]) != ("code", garden.id):
        return f"the public figures are those of {garden.id}, and this is another shop"
    if found["marks"]:
        return f"a run is marked, {found['marks'][0]}"
    if not found["figures"]:
        return "no answer came yet"
    if found["verdict"]["refused"]:
        return f"no verdict, {'; '.join(found['verdict']['refused'])}"
    if problem := basis.why_outdated(found["rests_on"], garden.questions):  # --shops had a copy of this shop
        return problem
    if found["verdict"]["missing"]:  # also when a limit stopped it: its counts would be read as those of the whole test
        return f"this is not the whole test, {'; '.join(found['verdict']['missing'])}"
    if found["figures"]["read"] is None:
        return "this model never answered"
    called = {
        "name": run["model_asked"],
        "host": run["host"],
        "api": run["api"],
        "options": run["model_options"],
        "timeout": run["timeout"],
    }
    if called != asked:
        return "these answers are those of another address, name of model, api, options or timeout than in models.toml"
    if not found["block"]["read"]:
        return "it has no public price, and a machine of yours is not free"
    stopped = tried and tried["broken"]
    if stopped and found["verdict"]["passed"] and basis.is_second_try(tried["rests_on"], found["rests_on"]):
        return (
            "a limit stopped the test of this model with this program in other runs:"
            " a second try needs a change that asks for a new test"
        )
    return None


def describe(found):
    """The number that each limit is about, the limits that broke, the tokens of the bill, and what this rests on."""
    stops = found["verdict"]["stops"]
    return {
        "date": found["tested_on"],
        "broken": [name for name, stop in stops.items() if not stop["holds"]],
        "seen": {name: stop["seen"] for name, stop in stops.items()},
        "read": round(found["figures"]["read"]),
        "written": round(found["figures"]["written"]),
        "rests_on": found["rests_on"],
    }
