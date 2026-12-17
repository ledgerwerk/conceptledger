from __future__ import annotations

from pathlib import Path

import pytest

from conceptledger.errors import ConceptledgerError
from conceptledger.project import init_project, load_paths


def test_init_uses_external_data_and_cache_work(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    project = tmp_path / "myproj1"
    project.mkdir()
    paths = init_project(project, external_root="../ledger")

    manifest = (project / ".ledger" / "ledger.toml").read_text()
    assert "[ledgers.conceptledger.mounts.data]" in manifest
    assert 'storage = "external"' in manifest
    assert 'root = "../ledger"' in manifest
    assert "[ledgers.conceptledger.mounts.work]" in manifest
    assert 'storage = "cache"' in manifest

    assert paths.data_root.is_dir()
    assert paths.work_root.is_dir()
    assert (tmp_path / "ledger" / ".ledger-store.toml").is_file()
    assert (project / ".ledger" / "conceptledger" / "config.toml").is_file()


def test_load_paths_rejects_corrupt_or_unsupported_config(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    project = tmp_path / "myproj-config"
    project.mkdir()
    paths = init_project(project)

    cases = (
        ("[broken", "invalid Conceptledger config"),
        (
            "schema_version = 2\nconcept_schema_version = 1\n",
            "unsupported schema_version",
        ),
        (
            "schema_version = 1\nconcept_schema_version = 2\n",
            "unsupported concept_schema_version",
        ),
    )
    for content, message in cases:
        paths.config_path.write_text(content, encoding="utf-8")
        with pytest.raises(ConceptledgerError, match=message):
            load_paths(project)
