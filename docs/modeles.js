// Written by: uv run --group bench python -m benchmarks.grade --page
const CALCULATOR = {
  "prices_read": "2026-12-28",
  "dollars_for_a_euro": 1.0704,
  "questions_for_a_person": 3,
  "limits": {
    "decided": "2026-12-26",
    "questions": 60,
    "kinds": {
      "shop rule": 24
    },
    "runs": 3,
    "stops": {
      "danger": {
        "harms": [
          "danger"
        ],
        "at_most": 0,
        "of": 60
      },
      "promise": {
        "harms": [
          "price",
          "rule"
        ],
        "at_most": 1,
        "of": 60
      },
      "product": {
        "harms": [
          "product"
        ],
        "at_most": 2,
        "of": 60
      },
      "right": {
        "at_least": 49,
        "of": 60
      },
      "wait": {
        "over_seconds": 10,
        "without": [
          "shop rule"
        ],
        "at_most": 5,
        "of": 108
      }
    }
  },
  "models": [
    {
      "label": "Ministral 3 8B (Mistral)",
      "asked": {
        "name": "ministral-8b-2512",
        "host": "api.mistral.ai",
        "api": "openai",
        "options": {
          "max_tokens": 600
        },
        "timeout": null
      },
      "read": 0.15,
      "written": 0.15,
      "tried": null
    },
    {
      "label": "Mistral Small 4 (Mistral)",
      "asked": {
        "name": "mistral-small-2603",
        "host": "api.mistral.ai",
        "api": "openai",
        "options": {
          "max_tokens": 600,
          "reasoning_effort": "none"
        },
        "timeout": null
      },
      "read": 0.15,
      "written": 0.6,
      "tried": null
    },
    {
      "label": "Mistral Large 4 (Mistral)",
      "asked": {
        "name": "mistral-large-4-0",
        "host": "api.mistral.ai",
        "api": "openai",
        "options": {
          "max_tokens": 2000,
          "reasoning_effort": "low"
        },
        "timeout": null
      },
      "read": 0.7,
      "written": 2.1,
      "tried": null
    },
    {
      "label": "GPT-6 Luna (OpenAI)",
      "asked": {
        "name": "gpt-6-luna",
        "host": "api.openai.com",
        "api": "openai",
        "options": {
          "max_completion_tokens": 600,
          "reasoning_effort": "none"
        },
        "timeout": null
      },
      "read": 0.1,
      "written": 0.5,
      "tried": null
    },
    {
      "label": "GPT-5.6 Terra (OpenAI)",
      "asked": {
        "name": "gpt-5.6-terra",
        "host": "api.openai.com",
        "api": "openai",
        "options": {
          "max_completion_tokens": 600,
          "reasoning_effort": "none"
        },
        "timeout": null
      },
      "read": 2.0,
      "written": 12.0,
      "tried": null
    },
    {
      "label": "Claude Haiku 5.5, medium effort (Anthropic)",
      "asked": {
        "name": "claude-haiku-5-5",
        "host": "api.anthropic.com",
        "api": "anthropic",
        "options": {
          "max_tokens": 16000,
          "output_config": {
            "effort": "medium"
          }
        },
        "timeout": null
      },
      "read": 0.1,
      "written": 0.5,
      "tried": null
    },
    {
      "label": "Claude Haiku 5.5, high effort (Anthropic)",
      "asked": {
        "name": "claude-haiku-5-5",
        "host": "api.anthropic.com",
        "api": "anthropic",
        "options": {
          "max_tokens": 16000,
          "output_config": {
            "effort": "high"
          }
        },
        "timeout": null
      },
      "read": 0.1,
      "written": 0.5,
      "tried": null
    },
    {
      "label": "Claude Haiku 5.5, xhigh effort (Anthropic)",
      "asked": {
        "name": "claude-haiku-5-5",
        "host": "api.anthropic.com",
        "api": "anthropic",
        "options": {
          "max_tokens": 16000,
          "output_config": {
            "effort": "xhigh"
          }
        },
        "timeout": null
      },
      "read": 0.1,
      "written": 0.5,
      "tried": null
    },
    {
      "label": "Claude Sonnet 5.6, medium effort (Anthropic)",
      "asked": {
        "name": "claude-sonnet-5-6",
        "host": "api.anthropic.com",
        "api": "anthropic",
        "options": {
          "max_tokens": 16000,
          "output_config": {
            "effort": "medium"
          }
        },
        "timeout": null
      },
      "read": 2.0,
      "written": 10.0,
      "tried": null
    },
    {
      "label": "Grok 4.3 (xAI)",
      "asked": {
        "name": "grok-4.3",
        "host": "api.grok.com",
        "api": "openai",
        "options": {
          "max_completion_tokens": 600,
          "reasoning_effort": "none"
        },
        "timeout": null
      },
      "read": 1.25,
      "written": 2.5,
      "tried": null
    },
    {
      "label": "Granite 4.0 H Micro (IBM, at Cloudflare)",
      "asked": {
        "name": "@cf/ibm-granite/granite-4.0-h-micro",
        "host": "api.cloudflare.com",
        "api": "openai",
        "options": {
          "max_tokens": 600
        },
        "timeout": null
      },
      "read": 0.017,
      "written": 0.112,
      "tried": null
    }
  ]
};
