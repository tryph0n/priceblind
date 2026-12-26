// Écrit par « uv run python -m benchmarks.mesurer ». Ne le modifiez pas : changez benchmarks/modeles.toml, puis relancez.
const PRICES_READ = "2026-12-25";
const MODELS = [
  {
    "label": "Ministral 3 8B",
    "by": "Mistral",
    "read": 0.15,
    "written": 0.15,
    "small": true,
    "measured": {
      "date": "2026-12-25",
      "local": true,
      "factor": 1.0,
      "read": 1834,
      "written": 71,
      "hidden": 0,
      "calls": 1.62,
      "seconds": 49.2,
      "amounts": 2,
      "money": 30,
      "incomplete": 0,
      "questions": 66
    }
  },
  {
    "label": "Mistral Small 4",
    "by": "Mistral",
    "read": 0.15,
    "written": 0.6,
    "small": true,
    "measured": null
  },
  {
    "label": "Mistral 5 Nano",
    "by": "Mistral, préversion (version d’essai)",
    "read": 0.105,
    "written": 0.3,
    "small": true,
    "measured": null
  },
  {
    "label": "Mistral 5 Flash",
    "by": "Mistral, préversion",
    "read": 0.21,
    "written": 0.6,
    "small": true,
    "measured": null
  },
  {
    "label": "Mistral Large 4",
    "by": "Mistral",
    "read": 0.7,
    "written": 2.1,
    "thinks": true,
    "measured": null
  },
  {
    "label": "GPT-6 Luna",
    "by": "OpenAI",
    "read": 0.1,
    "written": 0.5,
    "small": true,
    "measured": null
  },
  {
    "label": "Claude Haiku 5.5",
    "by": "Anthropic",
    "read": 0.1,
    "written": 0.5,
    "thinks": true,
    "more": 1.3,
    "added": 286,
    "measured": null
  },
  {
    "label": "Claude Sonnet 5.6",
    "by": "Anthropic",
    "read": 2.0,
    "written": 10.0,
    "thinks": true,
    "more": 1.3,
    "added": 285,
    "measured": null
  },
  {
    "label": "Claude Opus 5.6",
    "by": "Anthropic",
    "read": 4.0,
    "written": 20.0,
    "thinks": true,
    "more": 1.3,
    "added": 285,
    "measured": null
  }
];
