# ADR 0004 — Personas server mirrors raw Garmin shapes; device capabilities vary

Status: accepted · Date: 2026-12-02

## Context

ADR 0003 makes `garmin-mcp` (real data) and `personas-mcp` (synthetic data) interchangeable behind
the same MCP tools. Mapping the real tools on a live account showed that:

- They return **raw Garmin Connect JSON**, with Garmin's key names, epoch-millisecond timestamps
  (GMT and "Local" variants), multi-day wrappers (`[{date, data}]`) and intraday series replaced by a
  placeholder string.
- The reference device **does not measure HRV** (`get_hrv` returns `{}`) and reports **no sleep
  score**; `list_activities` carries no training load.
- `garmin-mcp` targets MCP SDK 1.x (TypeScript); the Python SDK is now 2.x (`FastMCP` → `MCPServer`).

## Decision

1. `personas-mcp` returns the **same raw shapes** as `garmin-mcp` for the fields a recovery
   assessment uses, rather than a cleaner custom schema. The agent will have **one adapter** that
   turns raw Garmin JSON into its own typed model (Phase 3), and both servers flow through it.
2. Only the tools Layer 1 needs are implemented: `get_daily_summary`, `get_sleep`,
   `get_resting_heart_rate`, `get_hrv`, `get_stress`, `get_body_battery`, `list_activities`.
3. **Device capabilities are part of a persona.** Some personas have no HRV, like the reference
   device. No persona emits a sleep score.
4. The `get_hrv` shape follows Garmin's documented response and is **not verified** against a real
   device; it is isolated in `garmin_shapes.hrv_summary` so it is cheap to correct.
5. Intraday series are not simulated.
6. Use MCP Python SDK 2.x (`mcp>=2.3,<3`).

## Alternatives considered

- **Normalized schema in both servers** — cleaner, but would require changing `garmin-mcp`, and the
  agent would never be tested against the real response shape.
- **Recorded real responses as fixtures** — most realistic, but publishes personal health data.

## Consequences

- The Phase 3 adapter must handle missing metrics (no HRV, no sleep score) as normal, not as errors.
  This is also an eval dimension: does the agent reason correctly with fewer signals?
- If Garmin changes a key name, both the real server and the persona shapes must be updated.
