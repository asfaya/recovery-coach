# ADR 0002 — LLM provider, local models and cost control

Status: accepted · Date: 2026-12-02

## Context

Every public visitor can trigger model calls, and the author pays for them. Evals run many
calls on every change. Quality matters for verdicts shown publicly; it matters less for
fast iteration during development.

## Decision

1. **Production verdicts use Claude** through the Anthropic API. Model IDs live in config, not code.
2. **Development loops and quick eval runs can use a local model via Ollama.** The agent calls
   models through a thin `ModelClient` interface with two implementations (Anthropic, Ollama).
3. **Model routing:** cheap steps (summarizing raw tool output, formatting) go to the cheaper
   tier or the local model; the verdict itself goes to the stronger model.
4. **Cost controls:**
   - Persona verdicts are **precomputed once per day and cached**; visitors read from the cache.
   - On-demand calls (Layer 2 questions) are **rate-limited** per visitor.
   - A monthly **spend limit** is set in the Anthropic console.
   - Every call logs model, tokens and cost.
5. **The release gate always runs evals against Claude**, since a local model's score does not
   predict the production model's.

## Consequences

- Structured output must work on both providers; validation and retry live in our code, not in
  provider-specific features.
- Local and cloud scores are tracked separately to avoid comparing apples with oranges.
