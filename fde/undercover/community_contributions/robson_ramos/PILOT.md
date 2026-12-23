# UnderCover pilot: Robson Ramos

My Week 1 Day 3 pilot, built with Claude Code on Opus 5.5 from `docs/SPEC.md`.

**Code:** https://github.com/RobsonRamos/IALab/tree/50d6244/fde/undercover
| **Plan:** [PLAN.md](https://github.com/RobsonRamos/IALab/blob/50d6244/fde/undercover/docs/PLAN.md)

## What I built

Six phases, one commit each:

1. SQLite records, a seed command and the read API
2. Decisions, sign-off and payment, with the $1,000 rule enforced in the backend
3. The UnderCover Agent on LangChain's `create_agent`, saving each step for the dashboard
4. The dashboard's queue and instructions pages, in light and dark mode
5. The claim page, with live agent steps and handler sign-off
6. Playwright tests on their own ports and database, so they never touch my data

The agent's tools are tied to the claim it is working, so a planted instruction in one claim can't reach another. After the plan, I added one option: a model whose name starts with `claude-` runs on Anthropic's own API.

## Results

The agent worked all 25 claims on GPT-6 Luna in 2 minutes 24 seconds with no failed runs: 15 approved, 6 declined and 4 referred. The three approvals over $1,000 stayed unpaid until sign-off.

Against the handlers' decisions:

| Claims | Right decision | Right decision and payout |
|---|---|---|
| Routine | 15 of 15 | 14 of 15 |
| Hard | 4 of 5 | 4 of 5 |
| Need the claims manual | 0 of 5 | 0 of 5 |
| All | 19 of 25 | 18 of 25 |

The five manual claims were expected to fail, since the pilot works from the policy wording alone. The other two misses were a dress the agent judged not essential (CLM-1004) and an approval where the handler referred an incomplete carrier confirmation (CLM-1025).

`npm run check` passes: 42 Python tests, 9 dashboard tests and 3 Playwright tests. The queue cost under a cent.

## Takeaways

- **Put the rule where the money moves.** The pay operation refuses a payout over $1,000 without sign-off, so a test can prove the rule holds even when a scripted agent tries to pay.
- **Finishing the queue is not the same as being right.** Every run completed cleanly, and only the comparison with the handlers showed where the agent goes wrong.
- **Check your setup before blaming the code.** My course folder sits inside a bigger repo, so the pre-commit hook was never installed until a root `lefthook.yml` pointed at it. And OpenRouter refused paid models, even with my own OpenAI key added, until the account had bought credits.
- **Free models are fine for a smoke test, not for a queue.** The free model decided one claim correctly but then stalled for over two minutes on its final reply, and 50 requests a day covers only a handful of claims.
