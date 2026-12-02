# Roadmap

Each phase ends with something that runs and can be shown. Phases are ordered so the
public link is useful as early as possible.

| # | Phase | Done when | Shows (job-posting language) |
|---|---|---|---|
| 0 | **Spec & decisions** | `docs/SPEC.md`, ADRs 0001–0003 | Written communication, product sense |
| 1 | **Harness first** | Public GitHub repo; `CLAUDE.md`; project skills; hooks (format, lint, typecheck, test on edit; block secrets); reviewer and test-writer subagents; CI on every PR with automated Claude review | Setting up coding agents for a codebase; reviewing their output |
| 2 | **Personas MCP server** | `servers/personas-mcp` serves ≥ 5 scenarios with the same tool shapes as `garmin-mcp` | Building MCP servers (Python), synthetic data |
| 3 | **Layer 1 agent + evals** | CLI produces a validated verdict for any persona-day; ~60 labeled persona-days; eval runner in CI posts the score on each PR; real-data mode works locally | Tool use, structured outputs, agent memory, evals, model routing |
| 4 | **Web app live** | Next.js app deployed; persona picker, today's verdict, timeline; daily precompute job; cost logging | Full-stack TS + Python, cloud deployment, UI decisions with a component library |
| 5 | **Auth + Stripe (test mode)** | Sign-in; "Pro" plan via Stripe Checkout; webhooks update entitlements; customer portal | Payments working end to end |
| 6 | **Layer 2 — "Why?"** | Follow-up questions with citations from user data + curated knowledge base; faithfulness evals | Retrieval / RAG, grounding, LLM-as-judge |
| 7 | **Layer 3 — Weekly plan** | Multi-agent planner with a safety reviewer and human approval | Agent orchestration (LangGraph or Agent SDK), guardrails, human-in-the-loop |
| 8 | **Write-ups** | README with architecture diagram; 3 posts; 2-minute demo video | Clear written communication |

Side quests (any time): publish a cleaned-up `garmin-mcp`; publish generic code-review skills
as a plugin.
