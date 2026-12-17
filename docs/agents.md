# Coding-agent contract

Conceptledger is a durable artifact store and workflow boundary. A coding agent uses the CLI while inspecting the actual source checkout. Conceptledger itself does not call an LLM.

## Recommended sequence

1. Run `conceptledger status --json`.
2. Read `ready_for_planning`, `blockers`, `warnings`, and `next_actions`. Do not infer readiness from `state == "approved"`.
3. If readiness is false, follow `next_actions` and address the listed blockers.
4. Run `conceptledger context --json` to locate the project, concept, captures, and artifacts.
5. Inspect the current source tree directly from the source checkout.
6. Normalize user input into `idea.md`, preserving uncertainties and user decisions.
7. Review relevant code, tests, architecture, configuration, and local history.
8. Store durable review conclusions in `review.md`. Do not store a chat transcript.
9. When planning is requested, create `concept.draft.md` and show it to the user.
10. Approve only after explicit user authorization.
11. Verify `ready_for_planning == true` before handing the approved path to Planledger.

## Human ownership

The user owns decisions, decision certainty, and approval. Use `confirmed` only for decisions the user explicitly agreed to. Keep tentative choices `provisional`; record delegated implementation choices as `implementation-discretion`; preserve unresolved choices as `human-decision-required`. Do not silently decide open product or scope questions.

Do not create a detailed implementation plan while Conceptledger is still refining a concept. Do not directly edit files in the resolved external data mount during normal operation. Use Conceptledger CLI commands for durable mutations.

## Machine contract

JSON is versioned with `schema_version: 1`. Status, context, and dossier data expose readiness through:

- `ready_for_planning`: whether current lineage and source review permit a Planledger handoff.
- `blockers`: stable codes explaining why the concept is not ready.
- `warnings`: non-blocking conditions, such as an unknown source revision.
- `next_actions`: suggested operations derived from the assessment.

A stale artifact remains available for recovery, but it does not satisfy readiness. Re-review, rebuild, or re-approval as directed by `next_actions`. Expected errors in JSON mode have this shape:

```json
{
  "schema_version": 1,
  "error": {
    "code": "concept-not-found",
    "message": "concept not found: selector"
  }
}
```

## Install the packaged skill

The skill is available from the installed package:

```bash
conceptledger skill show > /path/to/skills/conceptledger/SKILL.md
conceptledger skill path
```

The repository keeps the canonical source at `skills/conceptledger/SKILL.md` and includes an identical packaged copy.
