# Workflow

Conceptledger supports typed ideas, imported images or drawings, and camera captures. In every path, the coding agent inspects the actual source checkout and the user remains responsible for confirming decisions and authorizing approval.

## Typed or chat idea

```text
new
-> agent normalizes the idea into idea.md
-> source-aware discussion
-> review.md
-> concept.draft.md
-> explicit approval
```

Create a concept with `conceptledger new "Title"`. The agent can help turn the conversation into a concise `idea.md`, then inspect code, tests, architecture, and configuration before writing `review.md`. When the user wants to plan, the agent creates and shows `concept.draft.md`. The user must explicitly authorize `concept approve`.

## Existing image or drawing

```text
new
-> capture add IMAGE
-> vision-capable agent transcribes the capture
-> idea.md plus ASCII diagram
-> source-aware review
-> concept handoff
-> user verifies transcription
-> capture clear
```

Import an image using `conceptledger capture add PATH`. A vision-capable agent should preserve handwriting, headings, lists, annotations, and diagram direction. Represent diagrams as readable monospaced ASCII. Mark ambiguity instead of inventing details, then discuss material uncertainty with the user.

Captures are temporary, checkout-scoped inputs. Do not clear them until the user has verified the transcription and diagram interpretation. The normalized `idea.md` is the durable record.

## Termux camera

On Termux with Termux:API, use:

```bash
conceptledger new "Improve service boundaries"
conceptledger capture camera
```

Continue with the same transcription, verification, source review, and handoff flow. Camera capture is not available on ordinary desktop platforms; use `capture add` to import an image there.

## Approval and handoff

Approval is a separate mutation. Do not run `conceptledger concept approve` without explicit user authorization. After approval, run `conceptledger status --json`. Hand off the path from `conceptledger concept path` only when `ready_for_planning` is true. Otherwise inspect `blockers` and follow `next_actions`.
