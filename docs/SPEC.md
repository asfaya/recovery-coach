# Recovery Coach — Spec

Status: draft · Owner: project author · Last updated: 2026-12-02

## Problem

Wearables report dozens of daily metrics (resting heart rate, HRV, sleep stages, Body Battery,
stress, respiration) but rarely answer the question people actually have in the morning:

> "Is today a normal day, or is my body telling me something — and why?"

Vendor "readiness" scores are black boxes: a number with no reasoning, no memory of
context ("I rode hard yesterday"), and no way to ask follow-up questions.

## Users

- **The author**, with real Garmin data, running locally.
- **Public visitors** (hiring managers, engineers), who explore the app with
  **synthetic personas** — realistic generated data for scenarios such as "overreaching
  cyclist", "poor sleeper", or "getting sick". Visitors never connect a Garmin account.

This is a portfolio project, not a commercial product. Payments run in Stripe test mode.

## Core loop (Layer 1)

Every morning, per user or persona:

1. **Fetch** the last ~35 days of metrics through MCP tools (`get_sleep`, `get_hrv`,
   `get_resting_heart_rate`, `get_body_battery`, `get_stress`, `list_activities`, ...).
2. **Compute** a rolling baseline (30-day median per metric) and today's deltas —
   in plain Python, deterministically. The LLM never does arithmetic.
3. **Judge**: the agent receives today's numbers, the baseline, recent activities and its own
   recent verdicts (memory), and returns a **validated structured verdict**:

   ```json
   {
     "date": "2026-11-20",
     "level": "green | yellow | red",
     "headline": "Recovery dipped after Tuesday's ride; no illness signal.",
     "drivers": [
       {"metric": "body_battery_wake", "value": 44, "baseline": 61, "note": "−17, partial overnight recharge"}
     ],
     "likely_causes": ["51-min ride at avg HR 136 within 48 h"],
     "recommendation": "Easy day. Avoid intensity.",
     "watch_tomorrow": "If resting HR ≥ 56 without a ride, escalate to yellow.",
     "confidence": 0.7
   }
   ```
4. **Store** the verdict; the web app shows today's verdict and a timeline.

Design principle: **code does the math, the model does the judgment and the explanation.**

## Later layers (same product)

- **Layer 2 — "Why?"**: ask follow-up questions about any verdict. Answers are grounded in the
  user's data and a small curated knowledge base (sleep, HRV, training load), with citations.
- **Layer 3 — Weekly plan**: a multi-agent planner (load analyst, sleep analyst, planner,
  safety reviewer) proposes next week's training; the user approves before it is applied.
- **Pro plan (Stripe test mode)**: unlocks Layer 3 and a weekly report.

## Non-goals

- Medical advice. The app states this clearly; red verdicts suggest rest, never diagnosis.
- Letting visitors log in with Garmin credentials.
- A mobile app.

## Success criteria

| Metric | Target (Layer 1) |
|---|---|
| Agreement with labeled verdicts (eval set) | ≥ 85 % on level, 0 "green when it should be red" |
| Schema-valid outputs | 100 % (validated, retried on failure) |
| Cost per verdict | tracked per run; budget cap enforced |
| Public demo | loads without sign-in, shows ≥ 3 personas |

## Open questions

- How many labeled persona-days are enough for a meaningful eval set? (start: ~60)
- Which knowledge sources for Layer 2 are licensed for reuse?
