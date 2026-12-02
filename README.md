# Recovery Coach

A daily recovery coach built on wearable data. Every morning an agent reads sleep, heart-rate
variability, resting heart rate, Body Battery, stress and recent workouts through MCP tools,
compares them to a rolling baseline, and returns a validated verdict — green, yellow or red —
with the reasons behind it.

> Portfolio project. The public demo runs on synthetic personas; no real health data is published.
> Not medical advice.

**Status:** Phase 2 — synthetic personas MCP server ([`servers/personas-mcp`](servers/personas-mcp)).
See [`docs/ROADMAP.md`](docs/ROADMAP.md).

## How it is built

- **Spec first.** [`docs/SPEC.md`](docs/SPEC.md) defines the problem, non-goals and success criteria.
  Every significant technical decision is an ADR in [`docs/adr/`](docs/adr/).
- **Code does the math, the model does the judgment.** Baselines and deltas are deterministic Python;
  the LLM interprets them and returns a Pydantic-validated structured verdict.
- **Data through MCP only.** The agent never calls a data source directly. A real-data MCP server runs
  locally; a synthetic-personas MCP server backs the public demo
  ([ADR 0003](docs/adr/0003-data-sources-and-personas.md)).
- **Evals gate changes.** Changes to prompts, models, tools or schemas must report eval scores
  before and after.

## Working with coding agents in this repo

This repository is set up for AI coding agents (Claude Code) as a first-class contributor:

| Piece | Where | What it does |
|---|---|---|
| Project instructions | [`CLAUDE.md`](CLAUDE.md) | Architecture, rules and commands the agent follows |
| Hooks | [`.claude/settings.json`](.claude/settings.json), [`.claude/hooks/`](.claude/hooks/) | Block access to secrets, force-adding ignored files, force pushes and skipped checks; auto-format edited files |
| Subagents | [`.claude/agents/`](.claude/agents/) | `reviewer` (read-only, strong model) and `test-writer` |
| Skills | [`.claude/skills/`](.claude/skills/) | `new-adr`, `pr-description` |
| CI | [`.github/workflows/`](.github/workflows/) | Harness tests, secret scanning, automated Claude review on every PR |

The guard hook is itself tested: [`tests/hooks/test_guard.py`](tests/hooks/test_guard.py).

## Stack

Next.js + TypeScript + shadcn/ui · Python + FastAPI + Pydantic · MCP · Postgres · Claude (with a
local model via Ollama for development) — see [ADR 0001](docs/adr/0001-stack.md) and
[ADR 0002](docs/adr/0002-llm-provider-and-cost.md).

## Run it locally

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/) on your PATH.

```bash
uv sync                                   # install the workspace
uv run pytest -q                          # 100+ tests
PERSONA=getting_sick uv run personas-mcp  # MCP server over stdio
```

Personas: `steady`, `overreaching`, `getting_sick`, `poor_sleeper`, `bounce_back`. Opening the repo
in Claude Code registers the `personas` MCP server from [`.mcp.json`](.mcp.json), so you can ask
questions about a persona's data directly. Run `uv sync` once first.
