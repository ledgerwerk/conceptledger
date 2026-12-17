from __future__ import annotations

import uuid
from collections.abc import Mapping
from pathlib import Path

from ledgercore import (
    load_ledger_project,
    resolve_ledger_layout,
    write_ledger_manifest,
)
from ledgercore.config import LedgerProjectLocator
from ledgercore.errors import LedgerCoreError
from ledgercore.manifest import (
    LedgerProjectManifest,
    LedgerRegistration,
    MountDefinition,
)
from ledgercore.storage_binding import (
    initialize_config_binding,
    initialize_external_store,
    initialize_storage_binding,
    validate_external_store,
    validate_storage_binding,
)
from ledgercore.tomlio import read_ledger_manifest
from tomlkit import parse
from tomlkit.exceptions import TOMLKitError

from conceptledger.errors import ConceptledgerError, NotInitializedError
from conceptledger.models import Paths

TOOL_NAME = "conceptledger"
DEFAULT_EXTERNAL_ROOT = "../ledger"
CONFIG_TEXT = """schema_version = 1\nconcept_schema_version = 1\n"""


def _canonical_locator(project_root: Path) -> LedgerProjectLocator:
    root = project_root.resolve(strict=False)
    return LedgerProjectLocator(
        project_root=root,
        config_root=root / ".ledger",
        manifest_path=root / ".ledger" / "ledger.toml",
        local_config_path=root / ".ledger" / "ledger.local.toml",
        source="canonical",
    )


def _new_registration(external_root: str) -> LedgerRegistration:
    mounts = {
        "data": MountDefinition("data", "external", external_root),
        "work": MountDefinition("work", "cache", None),
    }
    return LedgerRegistration(TOOL_NAME, mounts)


def _with_registration(
    manifest: LedgerProjectManifest,
    registration: LedgerRegistration,
) -> LedgerProjectManifest:
    ledgers = dict(manifest.ledgers)
    ledgers[TOOL_NAME] = registration
    return LedgerProjectManifest(
        schema_version=3,
        project_uuid=manifest.project_uuid,
        project_name=manifest.project_name,
        ledgers=ledgers,
    )


def _validate_existing_registration(
    registration: LedgerRegistration,
    *,
    requested_external_root: str,
) -> None:
    mounts: Mapping[str, MountDefinition] = registration.mounts
    if set(mounts) != {"data", "work"}:
        raise ConceptledgerError(
            "existing conceptledger registration must contain exactly data and work mounts"
        )
    data = mounts["data"]
    work = mounts["work"]
    if data.storage != "external" or data.external_root != requested_external_root:
        raise ConceptledgerError(
            "conceptledger data mount already exists with a different storage/root; "
            "change storage through Ledgercore migration/local override tooling"
        )
    if work.storage != "cache":
        raise ConceptledgerError("conceptledger work mount must use cache storage")


def _validate_concept_config(path: Path) -> None:
    try:
        config = parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, TOMLKitError) as exc:
        raise ConceptledgerError(f"invalid Conceptledger config at {path}: {exc}") from exc
    for key in ("schema_version", "concept_schema_version"):
        version = config.get(key)
        if not isinstance(version, int) or isinstance(version, bool) or version != 1:
            raise ConceptledgerError(
                f"unsupported {key} {version!r} in Conceptledger config at {path}"
            )


def init_project(project_root: Path, *, external_root: str = DEFAULT_EXTERNAL_ROOT) -> Paths:
    root = project_root.resolve(strict=False)
    manifest_path = root / ".ledger" / "ledger.toml"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    if manifest_path.is_file():
        manifest = read_ledger_manifest(manifest_path)
        if not isinstance(manifest, LedgerProjectManifest) or manifest.schema_version != 3:
            raise ConceptledgerError(
                "Conceptledger requires a canonical Ledgercore schema-3 project"
            )
    else:
        manifest = LedgerProjectManifest(
            schema_version=3,
            project_uuid=str(uuid.uuid4()),
            project_name=root.name,
            ledgers={},
        )

    existing = manifest.ledgers.get(TOOL_NAME)
    if existing is None:
        manifest = _with_registration(manifest, _new_registration(external_root))
        write_ledger_manifest(manifest_path, manifest, preserve_comments=True)
    else:
        _validate_existing_registration(existing, requested_external_root=external_root)
        # Re-write only when this was a newly-created manifest with the registration already present.
        if not manifest_path.is_file():
            write_ledger_manifest(manifest_path, manifest, preserve_comments=True)

    config_path = root / ".ledger" / TOOL_NAME / "config.toml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    if not config_path.exists():
        config_path.write_text(CONFIG_TEXT, encoding="utf-8")

    _validate_concept_config(config_path)
    try:
        loaded = load_ledger_project(root)
        layout = resolve_ledger_layout(
            loaded.locator,
            loaded.manifest,
            TOOL_NAME,
            local_overrides=loaded.local_overrides,
        )
        data_mount = layout.mounts["data"]
        work_mount = layout.mounts["work"]

        external_store = data_mount.scoped_root
        marker = external_store / ".ledger-store.toml"
        if marker.exists():
            validate_external_store(external_store)
        else:
            initialize_external_store(external_store)

        initialize_config_binding(layout)
        initialize_storage_binding(data_mount, require_empty=False)
        initialize_storage_binding(work_mount, require_empty=False)
    except LedgerCoreError as exc:
        raise ConceptledgerError(str(exc)) from exc

    config_path = layout.tool_config_path or config_path
    _validate_concept_config(config_path)
    return Paths(
        project_root=root,
        config_path=config_path,
        data_root=data_mount.path,
        work_root=work_mount.path,
    )


def load_paths(start: Path, *, initialize_work: bool = False) -> Paths:
    try:
        loaded = load_ledger_project(start)
    except LedgerCoreError as exc:
        raise NotInitializedError(str(exc)) from exc
    if TOOL_NAME not in loaded.manifest.ledgers:
        raise NotInitializedError(
            "conceptledger is not registered; run `conceptledger init` from the project root"
        )
    try:
        layout = resolve_ledger_layout(
            loaded.locator,
            loaded.manifest,
            TOOL_NAME,
            local_overrides=loaded.local_overrides,
        )
        data_mount = layout.mounts["data"]
        validate_external_store(data_mount.scoped_root)
        validation = validate_storage_binding(data_mount, allow_missing=False)
        if not validation.valid:
            raise ConceptledgerError(validation.reason or "invalid Conceptledger data mount")
        if initialize_work:
            initialize_storage_binding(layout.mounts["work"], require_empty=False)
    except LedgerCoreError as exc:
        raise ConceptledgerError(str(exc)) from exc
    config_path = (
        layout.tool_config_path or layout.project_root / ".ledger" / TOOL_NAME / "config.toml"
    )
    _validate_concept_config(config_path)
    return Paths(
        project_root=layout.project_root,
        config_path=config_path,
        data_root=layout.mounts["data"].path,
        work_root=layout.mounts["work"].path,
    )
