# conceptledger

Conceptledger is the pre-planning ledger in the Ledgerwerk workflow. Use it when you have a rough idea, note, image, or drawing but are not ready to create an implementation plan.

```text
rough input
  -> conceptledger
  -> reviewed concept
  -> planledger
  -> plan
  -> taskledger
  -> tasks
```

A coding agent uses Conceptledger while inspecting the real source checkout. Conceptledger itself does not call an LLM, implement the resulting plan, or own tasks.

## Install

Conceptledger requires Python 3.10 or newer. Install the public package with:

```bash
python -m pip install conceptledger
conceptledger --version
```

For development, clone the repository and install its development dependencies:

```bash
python -m pip install -e ".[dev]"
```

## Five-minute workflow

Run these commands from the source project checkout:

```bash
conceptledger init
conceptledger new "Improve the service boundary"
conceptledger status --json
```

A coding agent can then normalize the idea, inspect relevant source and tests, discuss tradeoffs, and record durable conclusions. Conceptledger stores the artifacts supplied by the agent; it does not generate them by calling a model.

```bash
conceptledger idea set --file /tmp/idea.md
conceptledger review set --file /tmp/review.md
conceptledger concept set --file /tmp/concept.md
conceptledger concept show --draft
```

Approval is a separate, human-owned action. Only approve after explicit authorization, then verify readiness before handing the artifact to Planledger:

```bash
conceptledger concept approve
conceptledger status --json
conceptledger concept path
```

A concept is ready only when `ready_for_planning` is true. When it is false, inspect `blockers` and follow `next_actions`. An `approved` stage alone does not guarantee readiness.

## Images and diagrams

Use `conceptledger capture add IMAGE` to store a local image for the agent to inspect. On Termux with Termux:API, `conceptledger capture camera` can capture from the device camera. The agent should transcribe the image faithfully, represent diagrams as ASCII, and ask about ambiguities. Keep captures until the user verifies the normalized `idea.md`, then clear them with `conceptledger capture clear`.

## Discover the agent skill

The packaged workflow can be printed or located without inspecting `site-packages` manually:

```bash
conceptledger skill show
conceptledger skill path
```

Conceptledger does not require Pi and contains no Pi API integration.

## Documentation

- [Getting started](docs/getting-started.md)
- [Concept lifecycle and readiness](docs/concepts.md)
- [Workflow](docs/workflow.md)
- [CLI reference](docs/cli.md)
- [Coding agents](docs/agents.md)
- [Storage](docs/storage.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Release guide](docs/release.md)

Build the Sphinx documentation with `python -m sphinx -W -b html docs docs/_build/html`.

## Storage at a glance

By default, Conceptledger stores durable data in the sibling `../ledger` repository through Ledgercore's external data mount. Checkout-local work state and temporary captures use Ledgercore's cache mount. Conceptledger never automatically commits or pushes either the source repository or ledger data. See the [storage guide](docs/storage.md) for details.

## License

Apache License 2.0. See [LICENSE](LICENSE).
