from __future__ import annotations

from pathlib import Path

from conceptledger.project import init_project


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
