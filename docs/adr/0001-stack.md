# ADR 0001 — Application stack

Status: accepted · Date: 2026-12-02

## Context

The app needs a web frontend, an agent backend, storage, and a public deployment. The author
is strongest in Angular/NestJS, but the goal includes showing Python + TypeScript full-stack
work with a modern React component library.

## Decision

| Layer | Choice | Why |
|---|---|---|
| Frontend | **Next.js (App Router) + TypeScript + shadcn/ui + Tailwind** | Most common stack in AI product teams; shadcn is a real component library to build on |
| Backend / agent | **Python 3.11+, FastAPI, Pydantic v2**, managed with **uv** | Pydantic models double as the LLM output schema; Python has the strongest agent/eval ecosystem |
| Data access | **MCP** (Model Context Protocol) client in Python | The agent talks to data only through MCP tools, so the source can be swapped (see ADR 0003) |
| Database | **Postgres** (managed: Neon or Supabase — decided at deploy time) | Boring, relational, has `pgvector` for Layer 2 |
| Repo layout | Monorepo: `apps/web`, `apps/api`, `servers/personas-mcp`, `evals/` | One repo shows the whole system and the harness around it |

## Consequences

- Two languages and two toolchains (pnpm, uv) in one repo; CI must run both.
- The existing `garmin-mcp` server stays in TypeScript and is consumed over MCP — a deliberate
  demonstration that MCP is a language-neutral boundary.
