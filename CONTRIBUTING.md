# Contributing

priceblind is a small program in plain Python. The search, the checks and the prices use the standard library only;
FastAPI and uvicorn serve the chat box. We would like it to stay that small.

To report what broke on a real catalogue, or to try a paid model, see [Help wanted](README.md#help-wanted).

## Work on the code

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), Git and [Node.js](https://nodejs.org/). Clone the
repository, then run these checks. The CI runs them on each pull request, with a few more:

```bash
uv sync --group page
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

The group `page` holds what the tests of the benchmarks and of the results page need. A shop never installs it.

Read the files [in this order](docs/how-it-works.md#the-code), and look at the [diagrams](docs/diagrams/README.md).

## Change the page of the test results

[How it works, with a recipe for each change](results_page/README.md).
