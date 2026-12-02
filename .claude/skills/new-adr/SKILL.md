---
name: new-adr
description: Write a new Architecture Decision Record in docs/adr/. Use when a change introduces or reverses a technical decision (new dependency, provider, data store, framework, pattern), or when the user says "write an ADR" or "/new-adr".
---

# New ADR

1. List `docs/adr/` and take the next number (zero-padded to 4 digits).
2. Read the existing ADRs. If the new decision changes one, the old ADR gets
   `Status: superseded by ADR NNNN` and the new one links back to it.
3. Write `docs/adr/NNNN-short-kebab-title.md` with exactly this shape:

```markdown
# ADR NNNN — Title

Status: proposed | accepted · Date: YYYY-MM-DD

## Context

What problem or force makes a decision necessary now. Facts and constraints, not the solution.

## Decision

What we will do, stated plainly. A table if there are several parts.

## Alternatives considered

- **Option** — why not (one line each).

## Consequences

What becomes easier, what becomes harder, what we now have to do.
```

4. Keep it under one page. If you need more, the decision is probably two decisions.
5. Mark it `proposed` unless the user already decided; tell the user it needs their call.
