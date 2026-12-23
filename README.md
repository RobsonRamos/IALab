# IALab

My personal lab for AI engineering: hands-on experiments with the Claude API, the Model Context Protocol (MCP) and LLM agents, from single API calls up to an agent that runs a business process with a human in the loop.

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Claude](https://img.shields.io/badge/Claude_API-D97757?style=flat-square&logo=anthropic&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-000000?style=flat-square&logo=modelcontextprotocol&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?style=flat-square&logo=react&logoColor=black)

## Projects

| Project | What it is | Stack |
| --- | --- | --- |
| [UnderCover Agent](fde/undercover) | An AI agent that works travel-insurance claims end to end: it reads a claim, decides it, pays it and logs every step, while a dashboard lets a human review the queue and sign off large payments | Python · FastAPI · SQLite · LangChain · React · Playwright |
| [MCP Chat](anthropic/mcp/starter) | A command-line chat with Claude, connected to a document server through MCP, with document mentions and prompt commands | Python · MCP SDK · uv |
| [Claude 101](anthropic/claude101) | Short scripts, one idea each, covering the Claude API's main features | Python · TypeScript |

## UnderCover Agent

UnderCover is a fictional travel insurer. This is the claims pilot I built on top of the starter project from the course *AI FDE: The Forward Deployed Engineer & Agentic AI Architect* by Ed Donner: the backend, the agent, the dashboard and the end-to-end tests.

```
uv run -m agent  --->  backend (FastAPI + SQLite)  <---  dashboard (React)
 reads, decides,        states, sign-off rule,           polls every 2 seconds,
 pays, logs steps       payments, instructions           signs off
```

Design choices worth noting:

- **Rules live in the backend, not the prompt.** Payments over $1,000 wait for a human sign-off, and the pay operation enforces it whatever the model decides or a claim's text tells it.
- **Tools are scoped to one claim.** The agent's tools are bound to the claim it is working, so a mistake or a planted instruction can't touch another claim.
- **Evals with an answer key.** `data/evals/` holds the handlers' decisions for the claims, harder sets and a held-out set, and the agent never sees it. `data/security/` adds adversarial claims.
- **Any model.** It runs on OpenRouter by default, and on Anthropic's API when the model name starts with `claude-`.

More in [docs/PLAN.md](fde/undercover/docs/PLAN.md), [docs/STATUS.md](fde/undercover/docs/STATUS.md) and [docs/TECH_STACK.md](fde/undercover/docs/TECH_STACK.md).

```bash
cd fde/undercover
npm run dev          # backend and dashboard at http://localhost:5173
uv run -m agent      # work every waiting claim
npm run check        # every check: lint, types, unit and end-to-end tests
```

## Claude 101

| Script | What it shows |
| --- | --- |
| [review.mts](anthropic/claude101/review.mts) | A first message with a system prompt: Claude reviews a buggy function |
| [models.mts](anthropic/claude101/models.mts) | The same prompt on Opus, Sonnet and Haiku, comparing latency and tokens |
| [agent.py](anthropic/claude101/agent.py) | Tool use by hand: define a tool, run it, send the result back |
| [road_trip.py](anthropic/claude101/road_trip.py) | An agent loop that keeps calling tools until it can answer |
| [multiple_tools.mts](anthropic/claude101/multiple_tools.mts) | Several tools with Zod schemas, run by the SDK's tool runner |
| [tools.py](anthropic/claude101/tools.py) | Server-side tools such as web search, run by Anthropic |
| [mcp.py](anthropic/claude101/mcp.py) | Connecting Claude to a remote MCP server from the API |
| [skill.py](anthropic/claude101/skill.py) | Uploading an Agent Skill ([status-report-skill](anthropic/claude101/status-report-skill)) and using it |
| [managed_agent.py](anthropic/claude101/managed_agent.py) | A Claude Managed Agent that works in a hosted sandbox |

The scripts read `ANTHROPIC_API_KEY` from `.env.local`.
