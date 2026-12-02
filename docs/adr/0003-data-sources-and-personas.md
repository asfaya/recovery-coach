# ADR 0003 — Data sources: real Garmin data vs synthetic personas

Status: accepted · Date: 2026-12-02

## Context

Garmin has no public API for personal use; the author's `garmin-mcp` uses private endpoints
with the author's own session tokens. A public app cannot ask visitors for Garmin credentials,
and the author's health data must never be published.

## Decision

- The agent only reads data through **MCP tools with the same names and shapes** as `garmin-mcp`.
- Two interchangeable MCP servers:
  - **`garmin-mcp`** (existing, TypeScript): real data, **local use only**, never deployed.
  - **`personas-mcp`** (new, Python): serves **synthetic personas** generated from scenarios
    (baseline, overreaching, poor sleep, getting sick, recovery after illness).
- The **hosted app runs only on personas.** Real-data mode runs on the author's machine.
- **Evals:** the public eval set is built from labeled persona-days. A private eval set built
  from the author's real history stays local and is gitignored.

## Consequences

- The persona generator must produce realistic correlations (e.g. illness raises resting HR and
  respiration together, and lowers HRV), or the agent will learn to read fake patterns.
- Every scenario has a known "true" answer, which makes labeling the eval set cheap.
