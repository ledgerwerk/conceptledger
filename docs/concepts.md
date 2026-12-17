# Concepts and readiness

A **concept** is a durable, source-aware description of a problem and its desired outcome, prepared for a human-approved handoff to Planledger. Conceptledger stores the artifacts and their lineage. It does not create an implementation plan.

## Artifact lifecycle

The current lifecycle artifacts are:

| Stage           | Artifact           | Meaning                                           |
| --------------- | ------------------ | ------------------------------------------------- |
| `captured`      | local captures     | Temporary notes or images may exist.              |
| `idea`          | `idea.md`          | Normalized idea text.                             |
| `reviewed`      | `review.md`        | Durable conclusions from source-aware discussion. |
| `concept-draft` | `concept.draft.md` | Planning handoff awaiting explicit approval.      |
| `approved`      | `concept.md`       | Approved handoff artifact.                        |

Stages are contiguous. A downstream artifact is current only when its recorded upstream SHA-256 values match the current artifacts. Editing an idea invalidates its review lineage. Editing a review invalidates its handoff lineage. Editing the draft after approval invalidates approval lineage. Stale artifacts are retained so the user can recover by re-reviewing, rebuilding, or re-approving.

## Stage is not readiness

The `stage` describes the furthest current contiguous artifact. `ready_for_planning` is a stricter invariant. Readiness requires a current idea, current review, current concept draft, current approval, and no known source drift since review.

A known source revision mismatch is a blocker. An unavailable source revision is a warning, not a blocker. Therefore an `approved` stage does not by itself prove the concept is ready for Planledger.

Machine-readable status, context, and view output include `ready_for_planning`, `blockers`, `warnings`, and `next_actions`. Use those fields rather than inferring readiness from filenames or stage names. `schema_version` is currently `1`.

Examples of blocker codes include:

- `idea-missing`
- `review-missing`
- `review-stale-after-idea-change`
- `source-changed-since-review`
- `planning-handoff-missing`
- `handoff-stale-after-review-change`
- `approval-missing`
- `approved-handoff-stale`

Warnings include `source-revision-unknown` when the source review cannot be tied to a known Git revision.

## Decision certainty

Use these labels in durable review and concept text:

- `confirmed`: the user explicitly agreed to the decision.
- `provisional`: a recommendation or tentative direction that is not settled.
- `implementation-discretion`: an implementation choice delegated within stated constraints.
- `human-decision-required`: a product or scope choice that needs the user's decision.

Do not promote a recommendation to `confirmed` without explicit agreement. Unresolved `human-decision-required` items normally prevent final approval. Do not silently convert them to implementation discretion.

## Suggested concept structure

```markdown
# Concept: <title>

## Problem

What problem exists and why it matters.

## Desired outcome

What should be true after a successful implementation.

## Scope

### In scope

- ...

### Out of scope

- ...

## Current-system context

Source-aware observations that materially affect the concept.

## Decisions

- confirmed: ...
- implementation-discretion: ...

## Constraints

- ...

## Open questions

- human-decision-required: ...

## Source evidence

- Relevant paths, symbols, and revisions.

## Planning handoff

What Planledger should plan, without prescribing the detailed plan.
```
