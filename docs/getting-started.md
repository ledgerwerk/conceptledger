# Getting started

## Requirements and installation

Conceptledger supports Python 3.10 through 3.13. Install the published package with:

```bash
python -m pip install conceptledger
conceptledger --version
```

The `conceptledger` command must be available on `PATH`.

## Initialize a source project

Create or clone a private sibling ledger repository, then initialize Conceptledger from the source project:

```bash
cd ~/src/myproject
conceptledger init
```

By default, durable data is stored under `../ledger`. Use `conceptledger init --external-root PATH` to select another project-relative external store root. Initialization registers Conceptledger with Ledgercore. It does not initialize, commit, or push Git repositories.

Create and activate a concept:

```bash
conceptledger new "Improve the service boundary"
conceptledger status
```

When no concepts exist, human status explains how to create one. Machine status is available with `conceptledger status --json`.

## Normalize a typed idea

A coding agent uses the skill and the current source checkout to clarify the idea and produce a normalized artifact. Conceptledger does not call a model to generate this content.

```bash
conceptledger idea set --file /tmp/idea.md
conceptledger idea show
```

The idea should preserve the desired outcome, constraints, and any unresolved points without adding claims the user has not confirmed.

## Review against the source

Inspect relevant code, tests, configuration, and local history from the source checkout. Then store durable conclusions rather than a chat transcript:

```bash
conceptledger review set --file /tmp/review.md
conceptledger review show
```

A review records the source Git revision when one is available. The concept is not ready if the idea or review is stale or required downstream artifacts are missing.

## Prepare a planning handoff

When the user wants to move toward planning, create a self-contained concept handoff:

```bash
conceptledger concept set --file /tmp/concept.md
conceptledger concept show --draft
```

Approval is a separate human-visible action. Do not approve unless the user explicitly authorizes it. After approval, inspect readiness and obtain the artifact path:

```bash
conceptledger concept approve
conceptledger status --json
conceptledger concept path
```

Hand the approved path to Planledger only when `ready_for_planning` is true. If it is false, inspect `blockers` and follow `next_actions`.

## Work with images

Import an existing image with:

```bash
conceptledger capture add ~/Pictures/notes.jpg
conceptledger capture list
```

On Termux with Termux:API, capture from the camera with `conceptledger capture camera`. A vision-capable coding agent can transcribe handwriting and represent diagrams as ASCII. The user should verify the transcription before captures are deleted.

```bash
conceptledger capture clear
```

See [Workflow](workflow.md) for the typed, imported-image, and camera paths.
