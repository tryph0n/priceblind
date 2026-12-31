"""The effort of a model in words, where a filter does not give them."""

from results_page.efforts import NAMES

WORDS = {f"name_{effort}": name.lower() for effort, name in NAMES.items()} | {
    "with_default": "{effort} ({by_default} by default)",
}
