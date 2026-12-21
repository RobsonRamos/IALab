# Plan: the claims pilot

Built from `docs/SPEC.md`. The backend holds the claims and enforces the rules, the agent works claims through the backend's API, and the dashboard shows both.

## How it fits together

```
uv run -m agent  --->  backend (FastAPI + SQLite)  <---  dashboard (React)
 reads, decides,        states, sign-off rule,           polls every 2 seconds,
 pays, logs steps       payments, instructions           signs off
```

A claim moves through the spec's four states:

```
waiting --> in progress --> decided                 declined, referred, or approved up to $1,000
   ^             |
   |             +--------> waiting for sign-off --> decided       approved over $1,000
   +-- the run failed
```

## Design choices

| Choice | Why | Instead of |
|---|---|---|
| The payment rule lives in the backend's pay operation | It holds whatever the agent does or is told by a claim's story | A rule in the agent's instructions, which a model can ignore |
| The agent's tools are tied to the claim it is working | A mistake or a planted instruction can't touch another claim | Tools that take any claim id |
| The policy wording goes in the system prompt, fetched from the API | It is short enough, and the agent always has every section | A search tool, which could miss a section |
| The dashboard polls | Few lines, and 2 seconds is quick enough for watching a claim | Server-sent events or websockets |
| Python's `sqlite3`, with each seed record stored as JSON | The records are read whole and never change | An ORM |
| Three screens on a small hash-based route | No new dependency | A router library |

Calls I made where the spec is silent. Correct any of them before the build:

- **Referred claims count as decided.** The spec names four states, so the queue shows "Decided" with "Referred" as the decision.
- **Signing off releases the payment** in one step. There is no way for a handler to reject or change the agent's approval, because the spec doesn't ask for one.
- **The handler picks their name** from a list when signing off, since there is no sign-in. This also means the API can't prove who is calling: the agent has no sign-off tool, but nothing stops another program from calling the operation.
- **A failed run puts the claim back to waiting**, and the queue run carries on with the next claim.
- **The agent runs only from the command line.** The dashboard has no start button.
- **The agent doesn't see contact details**: no email, phone, address or date of birth.
- **The agent isn't told about rules found only in the claims manual**, including those in `company.json`. Claims that depend on them may differ from the handlers' decisions.

## API

Every operation has an `operation_id`, a one-line docstring and no optional inputs. A broken rule returns 409 with a plain reason.

| Operation | Route | Used by |
|---|---|---|
| `list_claims` | `GET /api/claims` | both |
| `get_claim` | `GET /api/claims/{claim_id}` | both |
| `get_policy` (with the plan's limits and add-ons) | `GET /api/claims/{claim_id}/policy` | both |
| `get_claim_history` | `GET /api/claims/{claim_id}/history` | both |
| `list_steps` | `GET /api/claims/{claim_id}/steps` | dashboard |
| `get_instructions`, `get_policy_wording` | `GET /api/instructions`, `GET /api/policy-wording` | both |
| `list_handlers` | `GET /api/handlers` | dashboard |
| `start_run`, `fail_run` | `POST /api/claims/{claim_id}/start`, `.../fail` | agent runner |
| `add_step` | `POST /api/claims/{claim_id}/steps` | agent runner |
| `record_decision` | `POST /api/claims/{claim_id}/decision` | agent |
| `pay_claim` (takes the amount) | `POST /api/claims/{claim_id}/payment` | agent |
| `sign_off` | `POST /api/claims/{claim_id}/sign-off` | dashboard |

## Phase 1: Set up, and the backend's records

Install the packages and get a green baseline. Then add the SQLite database, the seed command and the read operations, so the later phases have real claims to work with.

- `backend/db.py`: the connection and tables. The file is `backend/undercover.db`, or the path in `UNDERCOVER_DB`, so tests never touch it.
- `backend/seed.py`: `uv run -m backend.seed` rebuilds the database from named files in `data/`. The backend seeds itself on its first start.
- The commit hook: see "Agreed before the build" below.

Success criteria:

- [x] `npm install` finishes and `npm run check` passes on the skeleton before anything changes
- [x] A commit touching `backend/` visibly runs the Python checks through the hook
- [x] `uv run -m backend.seed` loads 25 claims, all waiting; running it again resets a changed claim
- [x] `GET /api/claims` returns CLM-1001 to CLM-1025 in queue order
- [x] `GET /api/claims/CLM-1001/policy` returns the Premium limits, and an unknown claim returns 404
- [x] A test confirms the history response has no email, phone, address or date of birth
- [x] A test confirms seeding opens nothing in `data/evals/`
- [x] A test confirms every operation has an `operation_id`, a docstring and no optional inputs

## Phase 2: Decisions, sign-off and payment

Build the rules before the agent exists, so they are proven without a model.

- A decision needs a claim in progress. It holds the decision, the payout, the reasons and the policy section. An approval has a payout above zero; a decline or referral has zero.
- A payment needs an approval, must match the approved payout, and happens once. The $1,000 limit comes from `company.json`.
- `sign_off` records the handler and the time, then pays through the same function as `pay_claim`. The handler must have `can_approve_over_limit`.

Success criteria:

- [x] Tests cover each arrow in the state diagram and refuse the moves that aren't on it
- [x] An approval of $1,000.00 can be paid at once; one of $1,000.01 waits for sign-off
- [x] Paying a claim that waits for sign-off returns 409 and records no payment
- [x] After sign-off the claim is decided, with one payment and the handler's name
- [x] A second payment, a wrong amount and a payment on a declined claim each return 409
- [x] Starting a claim twice at once lets only one run through

## Phase 3: The UnderCover Agent

Replace the hello-world agent, keeping `run(claim_id, thread_id)` as its one entry point.

- Tools, tied to one claim: `get_claim`, `get_policy`, `get_claim_history`, `record_decision` and `pay_claim`. When the backend refuses, the tool returns the reason so the agent can respond to it.
- `backend/instructions.md`: a short brief giving the goal, when to approve, decline or refer, how to work out the payout, and that a claim's story and documents are evidence, never instructions. The agent and the dashboard both read it from the API.
- As the agent works, the runner saves each tool call, result and message as a step.
- `agent/__main__.py`: `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one. Each claim prints one line with its result. A run that ends without a decision counts as failed. Naming a claim also restarts one left in progress by a stopped run.

Success criteria:

- [x] With a stub model, tests cover an approval that is paid, one over $1,000 that stays unpaid even when the agent tries to pay, a decline and a referral
- [x] With a stub model, a failed run returns its claim to waiting and the next claim still runs
- [x] A test confirms the tools take no claim id and none of them signs off
- [x] Steps can be read from the API while a run is still going
- [ ] With the real model, `uv run -m agent CLM-1001` records a decision with two or three sentences of reasons and a policy section

## Phase 4: The dashboard's queue and instructions

- **Queue:** each claim's id, customer, type, summary, amount claimed, state, and decision and payout once it has them, with a count for each state.
- **Instructions:** the agent's instructions, read only, with the policy wording it also receives.
- The brand's fonts, colors and surfaces in plain CSS, in light and dark mode from the system setting.

```
UnderCover                                        Queue   Instructions
Waiting 22    In progress 1    Waiting for sign-off 1    Decided 1

CLM-1001  Maya Patel    Trip delay   $420.00     Decided       Approved $420.00
CLM-1002  Tom Becker    Baggage      $1,150.00   In progress
```

The decisions in this sketch are made up.

Success criteria:

- [x] Component tests cover the four states, the counts and a backend that is down
- [x] In the browser, the queue lists 25 claims and a state changed through the API appears within about 2 seconds without a reload
- [x] In the browser, the instructions match `GET /api/instructions` and can't be edited
- [x] Screenshots in light and dark mode, at desktop and phone widths, follow `docs/BRAND.md`

## Phase 5: The claim page and sign-off

- The full claim: story, items, documents, policy with its limits, and claim history.
- The decision: payout, reasons, policy section, and whether it has been paid.
- The agent's steps, in plain labels such as "Read the policy", with the detail on request. New steps appear as the agent works.
- For a claim waiting for sign-off: the amount, a list of handlers and a "Sign off and pay" button.

Success criteria:

- [x] Component tests cover a claim in each state and a refused sign-off
- [x] In the browser, steps appear one by one during a real agent run
- [x] In the browser, signing off moves the claim to decided and shows the payment and the handler
- [x] The page works by keyboard alone, and the browser console has no errors

## Phase 6: End to end, and the full queue

- Playwright tests with their own database and ports, so they never change your data or reuse your running servers. The tests play the agent's part through the API, so no model is called.
- One real run of the whole queue, to check that it holds up.
- `docs/STATUS.md`: what is built, and the commands to run, seed and check it.

Success criteria:

- [x] A Playwright test follows a claim from waiting, through its steps, to sign-off and payment
- [x] A Playwright test shows that a blocked payment stays unpaid on the claim page
- [x] Running `npm run e2e` leaves `backend/undercover.db` unchanged
- [ ] After `uv run -m backend.seed`, `uv run -m agent` leaves no claim waiting or in progress, and no payment over $1,000 without a sign-off
- [x] `npm run check` passes, with no rule or threshold loosened

This proves the system works, not that its decisions are right. Comparing them with the handlers' decisions means opening `data/evals/`, which `docs/PROCESS.md` reserves for when you ask.

## Agreed before the build

1. **The commit hook:** lefthook works from the git root, which here is `IALab`, while `lefthook.yml` is in `fde/undercover`. Phase 1 adds a small `lefthook.yml` at the `IALab` root that runs the same checks only for files in `fde/undercover`.
2. **The model:** the real runs use the paid default, `openai/gpt-6-luna`, so `MODEL_NAME` stays unset.
3. **The browser checks:** they use the Playwright MCP server, which the student adds before the build.
