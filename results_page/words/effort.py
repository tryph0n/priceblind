"""The effort of a model in words, where a filter does not give them."""

from results_page.efforts import NAMES

WORDS = {f"name_{effort}": name.lower() for effort, name in NAMES.items()} | {
    "with_default": "{effort} ({by_default} by default)",
    "for_models": "{effort} for {models}",
    "of_round": "Effort: {efforts}.",
    "in_places": "{effort} in {places}",
    "change": "{before}, then {now}",
    "of_model": "Effort of the model: {effort}.",
    "not_set": "The run did not set the effort of the model.",
    "provider_uses": "The run did not set the effort of the model: the provider then uses {by_default}.",
}
