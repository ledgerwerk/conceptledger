from __future__ import annotations

from pathlib import Path

from conceptledger.captures import add_capture, clear_captures, list_captures
from conceptledger.models import Paths
from conceptledger.store import new_concept


def test_captures_are_outside_data_mount(tmp_path: Path) -> None:
    data = tmp_path / "external-data"
    work = tmp_path / "cache-work"
    data.mkdir()
    work.mkdir()
    paths = Paths(tmp_path, tmp_path / "config.toml", data, work)
    cid = new_concept(paths)

    source = tmp_path / "page.jpg"
    source.write_bytes(b"not-a-real-jpeg-but-enough-for-copy-test")
    target = add_capture(paths, cid, source)

    assert target.is_relative_to(work)
    assert not target.is_relative_to(data)
    assert list_captures(paths, cid) == [target]
    assert clear_captures(paths, cid) == 1
    assert list_captures(paths, cid) == []
