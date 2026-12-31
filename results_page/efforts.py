"""The effort of a run: how much its model was asked to work on each answer. Only this module reads it for the page."""

import json

from benchmarks import card

NOT_SET = "not_set"  # the value of a run that did not set its effort: a filter keeps no empty value


def split_options(run):
    """(the effort of a run, or NOT_SET, and its other options as JSON text)."""
    effort, others = card.split_effort(json.loads(run["model_options"]))
    if effort is None:
        return NOT_SET, run["model_options"]
    return effort, json.dumps(others, sort_keys=True, separators=(",", ":"))


def read_effort(run):
    """The effort of a run, or NOT_SET."""
    return split_options(run)[0]
