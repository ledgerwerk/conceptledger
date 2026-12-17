---
name: conceptledger
description: Refine rough software ideas against the current source tree and turn them into reviewed concepts before Planledger.
---

# Conceptledger

Use Conceptledger when the user has a rough software idea that should be understood, challenged, and refined against the current source code before implementation planning.

Conceptledger owns durable concept artifacts. It does not own the conversation, implementation plan, source code, or LLM configuration.

## Boundary

Conceptledger comes before Planledger:

```text
rough idea / paper / diagram
        -> source-aware discussion
        -> distilled review
        -> reviewed concept
        -> Planledger
```

Do not create an implementation plan while working in Conceptledger unless the user explicitly asks to leave the concept phase.

## Start every Conceptledger task

Start with the machine-readable lifecycle check:

```bash
conceptledger status --json
```

`status --json` is authoritative for readiness. Inspect `ready_for_planning`, `blockers`, `warnings`, and `next_actions`; do not infer readiness from `state` alone. If readiness is false, follow `next_actions` and address the listed blockers. If `state` is `empty`, ask whether to create a concept, or run `conceptledger new` when creation is clearly requested.

When a concept exists, inspect its current context:

```bash
conceptledger context --json
```

Use `context` as the agent handoff payload for project root, concept ID, capture and artifact paths, source revision, and next actions. Inspect the current source tree directly from the project checkout. Use `view --json` only when a richer presentation dossier is needed; it adds artifact metadata, source drift, semantic excerpts, and concept approval status.

## Temporary captures

Captures are local, checkout-scoped inputs. They are never durable concept records.

When captures exist and your current model can inspect images:

1. Read every capture in order.
2. Transcribe handwriting faithfully.
3. Preserve headings, lists, code, annotations, and explicit questions.
4. Convert diagrams into readable monospaced ASCII inside fenced `text` blocks.
5. Preserve arrow direction, labels, grouping, and important spatial relationships.
6. Mark anything ambiguous instead of silently inventing text or connections.
7. Discuss ambiguities with the user when they materially affect the concept.
8. Write the reviewed normalized result to a temporary Markdown file and store it with:

```bash
conceptledger idea set --file /tmp/conceptledger-idea.md
```

After the user has confirmed the normalized idea and the image is no longer needed, captures may be removed with:

```bash
conceptledger capture clear --yes
```

Do not clear captures before the user has had a chance to verify the transcription/diagram interpretation.

If the current model cannot inspect images, do not pretend to have read them. Explain that the capture first needs a vision-capable pass. Existing `idea.md` can still be used by a text-only model.

## Source-aware discussion

Once `idea.md` exists:

1. Read it.
2. Inspect relevant source files, tests, architecture/configuration, and local history as needed.
3. Evaluate the idea against what the code actually does.
4. Discuss strengths, problems, alternatives, constraints, and missing assumptions with the user.
5. Keep this exploratory. Do not jump to a detailed implementation plan.

Useful questions include whether the proposed boundary matches current responsibilities, whether the change actually reduces coupling, which behavior must remain stable, and whether a smaller change achieves the same goal.

## Distill the review

When the discussion has reached useful conclusions, create `review.md` through the CLI:

```bash
conceptledger review set --file /tmp/conceptledger-review.md
```

The review should contain only durable conclusions, not a chat transcript. Include:
Use this canonical durable structure, leaving a section empty when it has no content:

```markdown
# Review: <concept>

## Assessment

Short source-aware conclusion.

## Decisions

- confirmed: decisions explicitly agreed by the user.

## Constraints

- Constraints that downstream planning must preserve.

## Open questions

- Questions that genuinely remain unresolved.

## Source evidence

- Important files, symbols, revisions, or observations.
```

Mark decision certainty explicitly:

- `confirmed`: the user explicitly agreed to the decision.
- `provisional`: an agent recommendation or tentative direction, not a settled decision.
- `implementation-discretion`: an implementation choice delegated within stated constraints.
- `human-decision-required`: a product or scope choice that needs the user's decision.

Do not promote an agent recommendation to `confirmed` without explicit user agreement. Preserve unresolved choices as `human-decision-required` so downstream planning can ask about them.
Conceptledger records the current source Git revision when the review is stored.

## Build the planning handoff

Only when the user wants to move toward planning, create a self-contained concept handoff for Planledger or another planning agent.

Include the desired outcome, relevant source context, agreed direction, constraints, unresolved questions that should remain explicit, and the expected downstream output. Exclude irrelevant discussion history.

Store it as a draft:

```bash
conceptledger concept set --file /tmp/conceptledger-concept.md
conceptledger concept show --draft
```

The user owns approval. Do not run `conceptledger concept approve` unless the user explicitly asks you to approve/finalize the reviewed draft. The approved artifact path is:

```bash
conceptledger concept path
```

After explicit approval, check `conceptledger status --json`. Hand off the approved path only when `ready_for_planning` is true. If it is false, inspect `blockers` and follow `next_actions` instead.

## Mutation rule

Use the Conceptledger CLI for durable Conceptledger mutations. Do not edit files under the resolved external data mount directly unless diagnosing or repairing the tool itself.
