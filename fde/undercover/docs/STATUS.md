# Status

The pilot in `docs/PLAN.md` is built. The agent has worked the whole queue on the default model. Its decisions haven't been compared with the handlers' yet.

- `backend/`: the claims in SQLite, the operations that read them, and the rules for decisions, sign-off and payment
- `agent/`: the UnderCover Agent, which reads a claim, decides it, pays it and saves its steps. Its instructions are in `backend/instructions.md`
- `dashboard/`: the queue, each claim with its decision, agent steps and sign-off, and the agent's instructions. Pages refresh every two seconds
- `e2e/`: Playwright tests of sign-off, a blocked payment and the instructions, on their own ports and database

## Commands

- `npm run dev`: start the backend and the dashboard, at http://localhost:5173
- `uv run -m agent`: work every waiting claim in queue order
- `uv run -m agent CLM-1001`: work one claim, or restart one left in progress
- `uv run -m backend.seed`: reset every claim to waiting
- `npm run check`: run every check

The agent needs the backend running and `OPENROUTER_API_KEY` in `.env`. It uses `openai/gpt-6-luna`, or the model in `MODEL_NAME`. Claude models, such as `claude-opus-5-5`, use `ANTHROPIC_API_KEY` instead.

The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`. The backend creates it on its first start.
