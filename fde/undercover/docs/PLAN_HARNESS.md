# Plan: the agent's harness

Built from `docs/HARNESS.md`. The pilot's code fed the agent one claim at a time with the whole policy wording. Now a queue agent plans the run as a to-do list and hands each claim to a fresh claim agent, which looks up the sections of the wording and the manual it needs. The backend keeps the rules and the record of every run.

## How it fits together

```
uv run -m agent --cap 5
   |
   queue agent ---- write_todos, list_waiting_claims, finish_run ---> backend: the run, its to-do list, its summary
   |  work_claim(CLM-1004)
   v
   claim agent (fresh each time) ---- claim, policy, history,           ---> backend: the claim, its steps,
                                     search and read sections,               decision and payment
                                     record_decision, pay_claim
   |
   one line back: "CLM-1004: approved $186.00, paid" or "CLM-1004: failed, timed out"
```

A claim now has five states. The new one, **left for handler**, is a claim that failed twice. It is not a referral, which is a decision, and not waiting for sign-off, which is an approval.

```
waiting --> in progress --> decided
   ^             |    \---> waiting for sign-off --> decided
   |   1st failure|
   +--------------+
                  | 2nd failure
                  +-------> left for handler
```

## Design choices

| Choice | Why | Instead of |
|---|---|---|
| Every run is a record in the backend, with its cap, to-do list and summary | The dashboard can show the current run, and the backend can hold the cap and the check for missed claims | Keeping the run only in the agent's memory |
| The backend enforces the cap and refuses to finish a run that missed a claim | The rules hold even when the model forgets them, as the payment rule does | Asking the model to count |
| Our own `write_todos` tool, which saves the list through the API | The list must reach the dashboard, and it needs a "left for handler" state | LangChain's `TodoListMiddleware`, which keeps the list in the agent's memory only |
| `work_claim` is a tool that runs a claim agent and returns one line | Each claim starts clean, and the queue agent's context grows by a line per claim | One agent that works every claim in one long conversation |
| `work_claim` catches a claim's failure and reports it in its line | One bad claim never stops the run | Letting the error reach the queue agent |
| LangChain's `ModelRetryMiddleware` on both agents | Timeouts and provider errors are retried before they count as a failure | Writing our own retry loop |
| Search, table of contents and read-a-section tools over both documents | A handler looks things up. Searching finds rules hidden under general headings, such as wild animals under "Interpretation notes" | Handing over whole documents, or vector search, which these two short documents don't need |
| Instructions state the goal and the rules, not a script of steps | They stay short and readable, and the agent organizes its own work | Spelling out every tool call |

Calls I made where the brief is silent. Correct any of them before the build:

- **A claim's steps are kept across attempts.** A retried claim shows the failed attempt's steps, its error and the new attempt. Today a restart deletes them.
- **The cap counts claims, not attempts.** A claim tried twice in a run counts once.
- **`uv run -m agent CLM-1001` skips the queue agent.** It makes a run capped at one claim and works that claim directly.
- **A run interrupted by Ctrl+C or a crash** leaves its claims in progress. The next run starts by counting each one as a failed attempt and putting it back, or leaving it for a handler on its second failure.
- **The queue agent's own messages are not recorded as steps.** The to-do list and the summary show what it did, and every step on a claim is recorded on the claim.
- **One run at a time.** The backend can't tell a crashed run from a live one, so starting a run ends any earlier run still marked running, as failed, and recovers its claims.

## API changes

Every operation keeps an `operation_id`, a one-line docstring and no optional inputs.

| Operation | Route | Used by |
|---|---|---|
| `start_queue_run` (takes the cap) | `POST /api/runs` | agent runner |
| `get_current_run` | `GET /api/runs/current` | dashboard |
| `save_todos` | `POST /api/runs/{run_id}/todos` | queue agent |
| `finish_run` (takes the summary) | `POST /api/runs/{run_id}/finish` | queue agent |
| `fail_queue_run` | `POST /api/runs/{run_id}/fail` | agent runner |
| `start_claim` (now takes the run) | `POST /api/claims/{claim_id}/start` | `work_claim` |
| `fail_claim` (counts the attempt) | `POST /api/claims/{claim_id}/fail` | `work_claim` |
| `list_sections` | `GET /api/documents` | claim agent |
| `search_documents` | `GET /api/documents/search?query=` | claim agent |
| `read_section` | `GET /api/documents/{document}/sections/{number}` | claim agent, dashboard |
| `get_instructions` (both sets) | `GET /api/instructions` | both agents, dashboard |

`get_policy_wording` goes, since nothing is handed the whole wording any more.

## Phase 1: Runs, attempts and the documents in the backend

- A `runs` table: cap, status (running, finished or failed), to-do list, summary and times. A claim keeps the run that last started it and its attempts.
- Starting a run recovers claims left in progress by an earlier run, as above.
- A claim can start only inside a running run that has room under its cap. A failure moves it to waiting, or to left for handler on the second attempt.
- `finish_run` refuses while a waiting claim that hasn't failed twice could still fit under the cap, and names those claims.
- The wording and the manual are split into numbered sections at their `##` headings, with a table of contents and a simple word search that returns each matching section's title and the matching lines.
- `docs/SPEC.md`: the manual moves out of "Not for now", and "left for handler" joins the states the team sees.

Success criteria:

- [x] Tests cover the cap: with a cap of 2, a third claim can't start in that run
- [x] Tests cover a failure going back to waiting, a second failure being left for a handler, and a decided claim that can't fail or start again
- [x] Tests cover a new run ending an earlier run still marked running, and recovering the claim it left in progress
- [x] Tests show `finish_run` refusing while a waiting claim fits under the cap, naming it, and accepting once none does
- [x] `search_documents?query=wild animals` returns the manual section on interpretation notes, and `read_section` returns it whole
- [x] `GET /api/instructions` returns the queue and claim instructions
- [x] The test for operation ids, docstrings and required inputs still passes, and nothing opens `data/evals/`

## Phase 2: The claim agent

- The claim agent gets the claim instructions and no documents. Its tools are the pilot's five, tied to its claim, plus `list_sections`, `search_documents` and `read_section`.
- `backend/instructions/claim.md`: decide as a handler would, from the wording and the manual. Look up what the claim needs, and check the history as the manual's repeat-claim rule requires. Explain in two or three sentences, citing the sections used. Written from the two documents, never from `data/evals/`.
- `work_claim(claim_id)` runs the agent with `ModelRetryMiddleware`, then returns one line. Any failure, including no decision at the end, is reported through `fail_claim` and in the line. The claim's steps keep their earlier attempts.
- The default model becomes `deepseek/deepseek-v4.1-flash` with low reasoning effort. `MODEL_NAME` still overrides it, Claude models included.

Success criteria:

- [x] With a stub model, a claim agent searches, reads a section, decides and pays, and its steps record the section it read
- [x] With a stub model, an exception and a run that ends without a decision each return a "failed" line and put the claim back, never raising
- [x] A test shows the claim agent's tools reach only its own claim, and none of them signs off
- [x] A test shows the default model is DeepSeek V4.1 Flash, and that `MODEL_NAME` overrides it
- [x] A test shows the system prompt holds the claim instructions and not the policy wording

## Phase 3: The queue agent and the command line

- The queue agent's tools: `list_waiting_claims`, `write_todos`, `work_claim` and `finish_run`. Its instructions, `backend/instructions/queue.md`, give the goal: plan the run as a to-do list, work the claims in the order it chooses, keep the list current, try a failed claim again, and finish with a short summary for the handlers.
- If the queue agent stops without finishing, the runner tells it which claims remain and lets it carry on, twice at most, then fails the run. If the model fails outright, the runner fails the run and exits with an error.
- `uv run -m agent` works the queue, `uv run -m agent --cap 5` works at most five claims, and `uv run -m agent CLM-1001` works one. Each prints one line per claim and the summary.

Success criteria:

- [x] With stub models, a run capped at two works two claims, saves and updates its to-do list, finishes with a summary and leaves the rest waiting
- [x] With stub models, a claim that fails once is tried again in the same run and decided, and one that fails twice is left for a handler, and the run carries on after each
- [x] With a stub queue agent that tries to finish early, the refusal names the missed claim and the agent works it before finishing
- [x] A stub queue agent that stops without finishing is told what remains, and the run is failed after two tries
- [x] With a stub model, `uv run -m agent CLM-1001` still decides one claim

## Phase 4: The dashboard

- **Queue page:** a panel for the current run, with its cap, state, to-do list and, once finished, the summary. The list refreshes every two seconds like the rest of the page. "Left for handler" joins the counts and badges, in Raspberry, the brand's fifth color.
- **Claim page:** the sections the agent read, each opening the section's text, and its attempts. The steps keep plain labels, such as "Read manual section 9. Repeat claims".
- **Instructions page:** the queue and claim instructions, read only, in place of the policy wording.

```
Current run                                   Running, 3 of 5 claims
[done]              CLM-1001  Trip delay, Maya Patel
[done]              CLM-1004  Baggage delay, Danielle Okafor
[in progress]       CLM-1005  Passport, Oliver Grant
[to do]             CLM-1002  Baggage, Tom Becker
[left for handler]  CLM-1007  Baggage, Greg Kowalski
```

The run in this sketch is made up.

Success criteria:

- [x] Component tests cover the run panel in each state, a to-do list item in each state, and no run yet
- [x] Component tests cover a claim left for a handler, and a claim page listing the sections read
- [x] In the browser, a run driven through the API fills its to-do list and ticks it off without a reload
- [x] Screenshots in light and dark mode, at desktop and phone widths, follow `docs/BRAND.md`, and the console has no errors

## Phase 5: End to end, a live run and the documents

- Playwright tests that drive a run through the API, as in the pilot, with no model.
- One live run: reseed, then `uv run -m agent --cap 5` on the default model.
- `docs/SPEC.md`, `docs/TECH_STACK.md` and `docs/STATUS.md` describe the product as it now is.

Success criteria:

- [x] A Playwright test follows a run from its first to-do item to its summary on the queue page
- [x] A Playwright test shows a claim left for a handler, and a claim page with its sections read
- [x] After `uv run -m backend.seed`, `uv run -m agent --cap 5` works five claims on DeepSeek V4.1 Flash on its own. The dashboard shows the to-do list filling in and ticked off, and each claim's steps with the sections read. The other 20 claims stay waiting
- [x] `npm run check` passes, with no rule or threshold loosened

As in the pilot, this proves the harness works, not that the decisions are right. Scoring them against `data/evals/` comes in a later build, or when you ask.
