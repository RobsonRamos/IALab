# Status

The pilot is being built from `docs/PLAN.md`.

- `backend/`: the claims in SQLite, the operations that read them, and the rules for decisions, sign-off and payment
- `agent/`: a hello-world agent with one tool that calls the health route
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Commands

- `npm run dev`: start the backend and the dashboard, at http://localhost:5173
- `uv run -m backend.seed`: reset every claim to waiting
- `npm run check`: run every check

The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`. The backend creates it on its first start.
