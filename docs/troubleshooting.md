# Troubleshooting

## Conceptledger is not initialized

Run `conceptledger init` from the source project root. Initialization registers Conceptledger with Ledgercore and creates its project configuration.

## The external store marker is missing or invalid

Confirm the external root in `.ledger/ledger.toml` and that the configured store exists and is a valid Ledgercore external store. Do not create or edit storage markers manually. If the mount was moved, use Ledgercore's supported migration or binding tools before retrying Conceptledger.

## Storage binding does not match

The registered data and work mounts must resolve to their expected storage roots. Review the project manifest and local overrides. Use Ledgercore migration or binding tooling to move storage; do not copy files into a guessed path.

## No concepts exist

Run `conceptledger new "Title"` when a concept should be created. Human `status` reports this as an actionable empty state. JSON status uses `state: "empty"`, blocker `concept-missing`, and a create action.

## A selector is ambiguous or not found

Use the full concept ID or a unique ID prefix. Filesystem paths are not valid selectors. `conceptledger list` shows the IDs available in the current project.

## Camera capture is unavailable

`conceptledger capture camera` requires Termux and Termux:API. On other platforms, capture an image separately and import it with `conceptledger capture add PATH`.

## A review or handoff is stale

Inspect `conceptledger status --json` or `conceptledger context --json`. Follow `blockers` and `next_actions`. An idea change requires a new review. A review change requires rebuilding the concept draft. A draft change after approval requires approval again. Existing artifacts are retained for recovery.

## Source revision is unavailable

A review can still be stored when Git is unavailable, but Conceptledger reports `source-revision-unknown` as a warning. Run from a Git checkout and store a new review when source freshness needs to be established.

## Metadata is corrupt or uses a newer schema

Conceptledger reports malformed or unsupported metadata as a clean Conceptledger error and does not silently rewrite an unknown schema. Restore a valid backup or use the appropriate migration tooling; do not hand-edit the external data mount during normal operation.
