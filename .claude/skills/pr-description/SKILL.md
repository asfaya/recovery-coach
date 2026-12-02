---
name: pr-description
description: Write the description for a pull request in this repo. Use before running `gh pr create`, or when the user asks for a PR description or "/pr-description".
---

# PR description

Read the diff (`git diff main...HEAD`) and the commit messages, then write:

```markdown
## What

One or two sentences: the change, in user-visible or system-visible terms.

## Why

The problem it solves. Link the roadmap phase or ADR it belongs to.

## How

Key implementation choices a reviewer should know about. Skip the obvious.

## Evals

Required only if the change touches agent behavior (prompt, model, tools, output schema).

| Suite | Before | After |
|---|---|---|
| public | 0.00 | 0.00 |

Otherwise write: "No agent-behavior change."

## Testing

What was run and the result. Name anything not verified.
```

Rules:
- Write for a reviewer in another time zone who has not seen the conversation.
- No marketing words ("robust", "seamless"). No restating the diff line by line.
- If the change is large, say what to review first.
