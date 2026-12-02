# Recovery Coach

A daily recovery coach: an agent reads wearable metrics through MCP tools, compares them to a
rolling baseline, and returns a validated structured verdict (green / yellow / red, with reasons).
Portfolio project: public repo, public demo on synthetic personas, Stripe in test mode.

Read before non-trivial work: `docs/SPEC.md` (what and why), `docs/adr/` (decisions),
`docs/ROADMAP.md` (current phase and its "done when").

## Layout

| Path | What |
|---|---|
| `apps/api/` | Python 3.11+, FastAPI, Pydantic v2, managed with uv (Phase 3+) |
| `apps/web/` | Next.js App Router, TypeScript, shadcn/ui, Tailwind, pnpm (Phase 4+) |
| `servers/personas-mcp/` | Python MCP server with synthetic personas (Phase 2) |
| `evals/` | Eval cases and runner. `evals/private/` is gitignored |
| `docs/` | Spec, ADRs, roadmap |
| `notes/` | Author's private notes. Gitignored. Do not reference from public docs |

## Rules

- **Code does the math, the model does the judgment.** Baselines, medians and deltas are computed
  in Python and unit-tested. Never ask the LLM to calculate.
- **Every LLM output is a Pydantic model.** Validate; on failure retry once with the validation
  error, then fail loudly. No free-text parsing.
- **The agent reads data only through MCP tools.** No direct HTTP calls to data sources from agent
  code (ADR 0003).
- **Never put real health data in the repo.** Real data lives in `data/private/` and
  `evals/private/` (gitignored). Tests, fixtures and public evals use synthetic personas only.
- **Never read or write `.env` files.** Use `.env.example` for documenting variables.
- **Model IDs live in config**, never hard-coded (ADR 0002).
- A change that affects agent behavior (prompt, model, tools, schema) must include the eval score
  before and after in the PR description.
- New architectural decision → new ADR (`/new-adr`). Do not silently contradict an existing ADR.

## Workflow

- Work on a branch, open a PR, let CI and the automated review run. Do not push to `main`.
- PR descriptions follow `/pr-description`.
- Before calling a task done, run the checks for the parts you touched (see Commands).
- Use the `reviewer` subagent on your own diff before opening a PR.

## Commands

Python (uv workspace at the repo root; run from the root):

```
uv sync                      # install / update the workspace
uv run ruff format . && uv run ruff check .
uv run pyright
uv run pytest -q
PERSONA=getting_sick uv run personas-mcp   # run the personas MCP server (stdio)
```

If `uv` is not on PATH, use `python -m uv` for commands. The `personas` server in `.mcp.json` runs
`uv` directly, so it needs uv on PATH and a prior `uv sync` (the first sync is slower than MCP's
startup timeout). Personas: steady, overreaching, getting_sick, poor_sleeper,
bounce_back (`servers/personas-mcp/src/personas_mcp/scenarios.py`). The `personas` MCP server is
registered in `.mcp.json` for exploring data from Claude Code.

<!-- web:    cd apps/web && pnpm test && pnpm lint && pnpm typecheck  (Phase 4) -->
<!-- evals:  uv run python -m evals.run --suite public  (Phase 3) -->
