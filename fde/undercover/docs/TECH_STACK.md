# Tech stack

- `backend/`: FastAPI and SQLite. Every API operation has an `operation_id`, a one-line docstring and no optional inputs. Paying a claim is a separate operation that takes the amount.
- `agent/`: two LangChain `create_agent` agents on OpenRouter, with no other agent framework. A queue agent plans a run as a to-do list and calls a tool that runs a fresh claim agent on one claim and returns one line. LangChain's `ModelRetryMiddleware` retries model errors on both. The agents reach claims, documents and their instructions only through the backend's API. They use `deepseek/deepseek-v4.1-flash` with low reasoning effort by default, or the model in the environment variable `MODEL_NAME` if set, such as `openrouter/free`. A model whose name starts with `claude-`, such as `claude-opus-5-5`, runs on Anthropic's own API with `ANTHROPIC_API_KEY`.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests.
- `data/`: the business data the backend starts from. The agent never sees `data/evals/`, which holds the answer key.

Python 3.12 with uv, all in the root `pyproject.toml`. Node 26. The OpenRouter key is `OPENROUTER_API_KEY` in `.env`.
