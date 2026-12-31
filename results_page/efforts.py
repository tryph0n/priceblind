"""The effort of a run: how much its model was asked to work on each answer. Only this module reads it for the page."""

import json

from benchmarks import models

NOT_SET = "not_set"  # the value of a run that did not set its effort: a filter keeps no empty value
# In the order of the page, from the least work. A name that is not here goes last, as the provider writes it.
NAMES = {
    NOT_SET: "Not set by the run",
    "none": "None (no thinking before the answer)",
    "minimal": "Minimal",
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "xhigh": "Extra high",
    "max": "Maximum",
}
# What a provider uses when a request sets no effort, for the models that were asked in this way. A model that is not
# here has no known one, and the page says none. "Default effort level" of
# https://platform.claude.com/docs/en/build-with-claude/effort gives this one.
DEFAULTS = {
    "anthropic/claude-haiku-5-5": "medium",
    "INVENTED/thinker": "medium",  # the model of the invented rounds with efforts, in invented/story.py
}


def split_options(run):
    """(the effort of a run, or NOT_SET, and its other options as JSON text)."""
    effort, others = models.split_effort(json.loads(run["model_options"]))
    if effort is None:
        return NOT_SET, run["model_options"]
    return effort, json.dumps(others, sort_keys=True, separators=(",", ":"))


def read_effort(run):
    """The effort of a run, or NOT_SET."""
    return split_options(run)[0]


def describe_effort(run):
    """What the data file says of the effort of a run. What the provider does by itself never passes for its choice."""
    effort, others = split_options(run)
    by_default = DEFAULTS.get(run["model_id"]) if effort == NOT_SET else None
    return {"effort": effort, "effort_by_default": by_default, "other_options": others}


def list_efforts(data, column):
    """The efforts of the runs with their words, from the least work to the most."""
    order = list(NAMES)
    held = dict.fromkeys(run[column] for run in data["runs"])
    known = sorted(held, key=lambda effort: order.index(effort) if effort in NAMES else len(order))
    return {effort: NAMES.get(effort, effort) for effort in known}


def explain_effort(data, names):
    """What effort is, and what the provider did for the runs that did not set it. names: {model_id: its name}.

    When all the runs have the same effort, there is nothing to choose, and one sentence says it.
    """
    models = {}
    for run in data["runs"]:
        if run["effort_by_default"]:
            models.setdefault(run["effort_by_default"], {})[names[run["model_id"]]] = None
    efforts = list(list_efforts(data, "effort").items())
    if len(efforts) == 1:
        [(effort, name)] = efforts
        uses = [f"{NAMES[one].lower()} for {' and '.join(some)}" for one, some in models.items()]
        if effort == NOT_SET:
            return f"{name}: the provider then uses {' and '.join(uses)}." if uses else f"{name}."
        return f"{name} in every round."
    return " ".join(
        [
            "How much work the model puts into each answer. More work usually costs more and takes longer.",
            *(
                f"When a run did not set it, the provider uses {NAMES[effort].lower()} for {' and '.join(some)}."
                for effort, some in models.items()
            ),
        ]
    )
