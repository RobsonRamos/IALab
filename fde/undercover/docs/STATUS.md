# Status

The pilot in `docs/PLAN.md` is built. On the pilot's model the agent matched the handlers' decision on 19 of the 25 claims, and their payout too on 18. It missed most claims that turn on the claims manual, which it hadn't seen.

The harness in `docs/PLAN_HARNESS.md` is built. A queue agent plans each run as a to-do list and hands each claim to a fresh claim agent, which looks up the sections of the wording and the manual it needs. A run capped at five claims on DeepSeek V4.1 Flash took under two minutes: four claims approved and paid, one approved for $3,750 and waiting for sign-off. The harness's decisions haven't been compared with the handlers' yet.

- `backend/`: the claims in SQLite, the operations that read them, the rules for decisions, sign-off and payment, runs over the queue, and the wording and the manual in numbered sections. The agent's instructions are in `backend/instructions/`
- `agent/`: the UnderCover Agent. `agent/queue.py` plans a run and hands out claims; `agent/main.py` works one claim, looking up the sections it needs
- `dashboard/`: the queue with the current run and its to-do list, each claim with its decision, the sections read, agent steps and sign-off, and the agent's instructions. Pages refresh every two seconds
- `e2e/`: Playwright tests of sign-off, a blocked payment, the instructions, a run's to-do list and a claim left for a handler, on their own ports and database, one test at a time

## Commands

- `npm run dev`: start the backend and the dashboard, at http://localhost:5173
- `uv run -m agent`: work the whole queue
- `uv run -m agent --cap 5`: work at most five claims
- `uv run -m agent CLM-1001`: work one claim
- `uv run -m backend.seed`: reset every claim to waiting
- `npm run check`: run every check

The agent needs the backend running and `OPENROUTER_API_KEY` in `.env`. It uses `deepseek/deepseek-v4.1-flash`, or the model in `MODEL_NAME`. Claude models, such as `claude-opus-5-5`, use `ANTHROPIC_API_KEY` instead.

The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`. The backend creates it on its first start, and replaces a database from before runs existed.
