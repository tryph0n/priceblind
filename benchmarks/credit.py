"""What the page of the public dataset and the results page both say, so that the two never differ."""

DATASET = "sam-bot/priceblind-runs"  # the page names it too, in site/data/load.js, and so does the card of its Space
SPACE = "sam-bot/priceblind-tests"  # the results page
ADDRESS = "https://sam-bot-priceblind-tests.static.hf.space/"  # the same, without the bar of huggingface.co above it
# The page shows nothing before a choice, so a link to it carries one. The README of the project has the same link.
VIEW = f"{ADDRESS}#explore?models=anthropic%2Fclaude-haiku-5-5"
AUTHOR = "tryph0n"
TITLE = "Answers of AI models to the customers of a shop"
# The terms of some providers ask to say to each reader that an AI wrote the answers.
WARNING = (
    "AI models wrote these answers, and a fact in them can be false: a price, a rule of the shop, advice on safety."
    " Check it before any use."
)
PROVISIONAL = "A provisional grade comes from an AI model, and nobody checked it."
