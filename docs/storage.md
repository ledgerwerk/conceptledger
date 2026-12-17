# Storage

Conceptledger uses Ledgercore for project registration, mount resolution, and storage bindings. The project manifest declares two mounts:

```toml
[ledgers.conceptledger.mounts.data]
storage = "external"
root = "../ledger"

[ledgers.conceptledger.mounts.work]
storage = "cache"
```

The default data mount points to the sibling `../ledger` repository. The work mount is checkout-local cache data. Both paths are resolved by Ledgercore; use `conceptledger init --external-root PATH` to select a different project-relative external root.

## Durable concept data

Durable records live below the Conceptledger data mount, scoped to the Ledgercore project UUID:

```text
<external-root>/conceptledger/<project-uuid>/data/concepts/
└── concept-<uuidv7>/
    ├── meta.toml
    ├── idea.md
    ├── review.md
    ├── concept.draft.md
    └── concept.md
```

`meta.toml` contains the concept identifier, timestamps, supported schema version, artifact SHA-256 values, lineage hashes, and the recorded review source revision when available. The current program validates metadata before using it and preserves unknown fields when rewriting supported records.

## Checkout-local work and captures

The work mount holds checkout-specific state such as the active concept selector and temporary image captures. Captures are useful inputs for transcription, not durable concept history. Keep them until the user has verified the normalized idea and ASCII diagram, then remove them with `conceptledger capture clear`.

## Git and privacy boundary

The external data mount can be a private sibling Git repository and may contain records for multiple source projects. Conceptledger does not automatically commit or push either the source code or ledger data. It also does not archive images as durable concept artifacts.

The source Git revision is recorded when a review is stored, when available. A known later HEAD change blocks readiness. An unavailable revision is reported as a warning.
