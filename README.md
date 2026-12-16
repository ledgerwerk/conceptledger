# conceptledger

`conceptledger` is a small Ledgerwerk-style CLI for the phase **before Planledger**.
It helps you turn rough software ideas—including photographed handwritten notes and diagrams—into source-aware reviewed prompts without storing the photos in Git.

Conceptledger itself does not call an LLM. Start your coding harness (for example Pi) from the source checkout and let its Conceptledger skill drive the CLI while the harness inspects the actual project code.

## Product boundary

```text
paper / rough idea
       |
       v
 temporary capture       (Ledgercore cache; never Git)
       |
       v
     idea.md              normalized text + ASCII diagrams
       |
       v
 source-aware discussion (Pi/coding agent in the source checkout)
       |
       v
    review.md             durable conclusions, source revision recorded
       |
       v
 prompt.draft.md
       |
       v
    prompt.md             explicit human approval
       |
       v
    Planledger
```

Conceptledger does **not** own implementation plans, chat transcripts, source code, LLM/provider configuration, or durable image archives.

## Storage model

The MVP uses Ledgercore schema 3 with two mounts:

```toml
[ledgers.conceptledger.mounts.data]
storage = "external"
root = "../ledger"

[ledgers.conceptledger.mounts.work]
storage = "cache"
```

`conceptledger init` registers this in the source project's `.ledger/ledger.toml` and creates `.ledger/conceptledger/config.toml`.

With these sibling directories:

```text
~/src/
├── myproj1/        # source Git repository
└── ledger/         # your private Git repository
```

Ledgercore resolves durable Conceptledger data below the private repository as:

```text
../ledger/conceptledger/<project-uuid>/data/
└── concepts/
    └── concept-<uuid7>/
        ├── meta.toml
        ├── idea.md
        ├── review.md
        ├── prompt.draft.md
        └── prompt.md
```

Temporary images and active-checkout state live in Ledgercore's checkout-local cache mount, not in either Git repository.

## Install for development

```bash
git init
python -m pip install -e ".[dev]"
```

The project intentionally has **no `src/` layer**. Versions are derived from Git tags using `setuptools_scm`.

## Initial setup

Create or clone your private sibling ledger repository first:

```bash
cd ~/src
git clone <your-private-ledger-remote> ledger
# or: mkdir ledger && git -C ledger init
```

Then from a source project:

```bash
cd ~/src/myproj1
conceptledger init
```

This does not initialize or push Git repositories for you.

## Phone / Termux flow

Create a concept and take a photo using Termux:API:

```bash
cd ~/src/myproj1
conceptledger new "Refactor service boundary"
conceptledger capture camera
```

Or import an existing camera image:

```bash
conceptledger capture add ~/storage/dcim/Camera/IMG_1234.jpg
```

Inspect what an agent will see:

```bash
conceptledger context
```

Then start Pi from the **source project**:

```bash
pi
```

Example user instruction:

> Load the Conceptledger skill and review the new concept. Read my drawing, convert the diagram to ASCII, inspect the current source code, and discuss whether this would be a good refactoring.

Pi has the source tree as its working context. The skill tells it to use `conceptledger context`, inspect temporary captures when vision is available, write the normalized idea, examine the source code, and later distill the discussion.

## Core CLI

```text
conceptledger [--json] COMMAND
conceptledger init [--external-root ../ledger]
conceptledger new [TITLE]
conceptledger use CONCEPT
conceptledger list
conceptledger status [CONCEPT] [--json]
conceptledger view [CONCEPT] [--details] [--full] [--json]
conceptledger export [CONCEPT] [--file FILE]
conceptledger context [CONCEPT] [--json]

conceptledger capture add IMAGE... [--concept ID]
conceptledger capture camera [--concept ID] [--camera N]
conceptledger capture list [--concept ID]
conceptledger capture clear [--concept ID]

conceptledger idea set --file FILE [--concept ID]
conceptledger idea show [--concept ID]

conceptledger review set --file FILE [--concept ID]
conceptledger review show [--concept ID]

conceptledger prompt set --file FILE [--concept ID]
conceptledger prompt show --draft [--concept ID]
conceptledger prompt approve [--concept ID]
conceptledger prompt show [--concept ID]
conceptledger prompt path [--concept ID]
```

Global `--json` precedes the command and applies to `list`, `status`, `view`, and `context`. `status` and `context` also retain their command-local `--json` aliases.

These commands serve distinct purposes:

- `status` checks the current concept lifecycle and artifact checklist. `status --json` returns an `empty` state with `active_concept: null` and a create action when no concepts exist.
- `view` is the concise human presentation of the idea, conclusions, open questions, source freshness, prompt state, and next action.
- `view --details` adds diagnostic identity, paths, revisions, timestamps, lifecycle, captures, and artifact metadata.
- `view --full` renders the durable artifact contents as Markdown. An unchanged draft is not repeated after prompt approval.
- `view --json` emits the complete machine presentation dossier, including artifact details and semantic excerpts. The global form is `conceptledger --json view`. Human flags are ignored when JSON output is selected.
- `context` is the agent handoff payload with capture and artifact paths, source revision, and next actions.
- `export` writes a portable, lossless Markdown dossier to stdout or `--file`.

Concept selectors accept the full ID or a unique prefix.

## Why captures are cache data

The paper remains the original source. A photo exists only to get the idea into the model. Once `idea.md` contains a reviewed transcription and ASCII representation of the diagram, the image can be deleted:

```bash
conceptledger capture clear
```

Because captures use Ledgercore's checkout-scoped cache mount, they are not synchronized to your PC. The durable `idea.md`, `review.md`, and prompt are synchronized by your private ledger Git repository.

## Source revision

When an agent stores a review with:

```bash
conceptledger review set --file /tmp/review.md
```

Conceptledger records the current source repository `git rev-parse HEAD` in `meta.toml`. This makes later reviews traceable to the code state the agent inspected.

## Pi skill

The repository contains:

```text
skills/conceptledger/SKILL.md
```

Make that skill available to your Pi installation using your normal skill installation/symlink workflow. Conceptledger does not require Pi and contains no Pi API integration.

## Private ledger Git

Conceptledger deliberately does not run `git pull`, `commit`, or `push`. Your external store can contain data from several Ledgercore projects and can be synchronized normally:

```bash
git -C ../ledger status
git -C ../ledger add .
git -C ../ledger commit -m "Update concepts"
git -C ../ledger push
```

## License

Apache License 2.0. See `LICENSE`.
