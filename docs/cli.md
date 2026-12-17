# Command-line reference

Run commands from the registered source project checkout. Use `conceptledger --help` or `conceptledger GROUP --help` for live options. Selectors are full concept IDs or unique concept-ID prefixes. Filesystem paths are not selectors.

Global `--json` precedes a command and applies to `list`, `status`, `view`, and `context`. `status` and `context` also accept a command-local `--json` option. JSON responses use `schema_version: 1`; expected Conceptledger errors use an object containing `schema_version` and an `error` with `code` and `message`.

## Project and concept commands

| Command                                                      | Purpose                                                                                                                     |
| ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| `conceptledger --version`                                    | Print the installed version.                                                                                                |
| `conceptledger init [--external-root PATH]`                  | Register Conceptledger in the current Ledgercore project. The default external root is `../ledger`.                         |
| `conceptledger new [TITLE]`                                  | Create and activate a concept.                                                                                              |
| `conceptledger use CONCEPT`                                  | Select the active concept for this checkout. Accepts a full ID or unique prefix.                                            |
| `conceptledger list`                                         | List durable concepts. `--json` returns an object with `schema_version` and a `concepts` array.                             |
| `conceptledger status [CONCEPT] [--json]`                    | Show lifecycle, readiness, blockers, warnings, and next actions. Human status gives a creation hint when no concepts exist. |
| `conceptledger context [CONCEPT] [--json]`                   | Emit the agent handoff payload, including capture and artifact paths.                                                       |
| `conceptledger view [CONCEPT] [--details] [--full] [--json]` | Render a human-facing dossier, add diagnostic metadata, show full artifacts, or emit JSON.                                  |
| `conceptledger export [CONCEPT] [--file FILE]`               | Export a portable Markdown dossier to stdout or a file.                                                                     |

The default human view omits absolute storage paths. `view --details` includes diagnostic paths and artifact metadata. The JSON dossier includes machine-readable paths.

## Artifact commands

| Command                                                | Purpose                                                                                                                             |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------- |
| `conceptledger idea set --file FILE [--concept ID]`    | Store the normalized `idea.md`.                                                                                                     |
| `conceptledger idea show [--concept ID]`               | Print `idea.md`.                                                                                                                    |
| `conceptledger review set --file FILE [--concept ID]`  | Store `review.md` and record the source Git revision when available.                                                                |
| `conceptledger review show [--concept ID]`             | Print `review.md`.                                                                                                                  |
| `conceptledger concept set --file FILE [--concept ID]` | Store `concept.draft.md`. A current review is required.                                                                             |
| `conceptledger concept show [--draft] [--concept ID]`  | Print the approved `concept.md`, or the draft with `--draft`.                                                                       |
| `conceptledger concept path [--draft] [--concept ID]`  | Print the existing approved or draft artifact path. Missing files are errors.                                                       |
| `conceptledger concept approve [--yes] [--concept ID]` | Show the draft and request explicit confirmation. `--yes` skips the prompt and must be used only after explicit user authorization. |

## Capture commands

| Command                                                    | Purpose                                                                                |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `conceptledger capture add IMAGE... [--concept ID]`        | Import one or more local images into checkout-scoped temporary storage.                |
| `conceptledger capture camera [--concept ID] [--camera N]` | Capture from a Termux:API camera where supported.                                      |
| `conceptledger capture list [--concept ID]`                | Print the temporary capture paths.                                                     |
| `conceptledger capture clear [--concept ID] [--yes]`       | Delete captures after the user verifies the transcription. `--yes` skips confirmation. |

## Skill commands

| Command                    | Purpose                                       |
| -------------------------- | --------------------------------------------- |
| `conceptledger skill show` | Print the packaged Conceptledger agent skill. |
| `conceptledger skill path` | Print the installed skill file path.          |

## Lifecycle notes

A successful write does not necessarily mean the concept is ready. `ready_for_planning`, `blockers`, `warnings`, and `next_actions` are the authoritative readiness fields. See [Concepts and readiness](concepts.md) and [Coding agents](agents.md).
