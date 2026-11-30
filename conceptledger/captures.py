from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from conceptledger.errors import ConceptledgerError
from conceptledger.models import Paths
from conceptledger.store import resolve_concept

_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def list_captures(paths: Paths, concept_id: str) -> list[Path]:
    cid = resolve_concept(paths, concept_id)
    directory = paths.capture_dir(cid)
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.iterdir() if path.is_file())


def add_capture(paths: Paths, concept_id: str, source: Path) -> Path:
    cid = resolve_concept(paths, concept_id)
    src = source.expanduser().resolve()
    if not src.is_file():
        raise ConceptledgerError(f"capture source does not exist: {source}")
    suffix = src.suffix.lower()
    if suffix not in _IMAGE_SUFFIXES:
        raise ConceptledgerError(
            f"unsupported capture type {suffix or '<none>'}; use jpg, jpeg, png, or webp"
        )
    directory = paths.capture_dir(cid)
    directory.mkdir(parents=True, exist_ok=True)
    index = 1
    while True:
        target = directory / f"image-{index:04d}{suffix}"
        if not target.exists():
            break
        index += 1
    shutil.copy2(src, target)
    return target


def camera_capture(paths: Paths, concept_id: str, *, camera: int = 0) -> Path:
    executable = shutil.which("termux-camera-photo")
    if executable is None:
        raise ConceptledgerError(
            "termux-camera-photo is not available; install Termux:API or use `capture add`"
        )
    cid = resolve_concept(paths, concept_id)
    directory = paths.capture_dir(cid)
    directory.mkdir(parents=True, exist_ok=True)
    index = 1
    while (directory / f"image-{index:04d}.jpg").exists():
        index += 1
    target = directory / f"image-{index:04d}.jpg"
    try:
        subprocess.run(
            [executable, "-c", str(camera), str(target)],
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        target.unlink(missing_ok=True)
        raise ConceptledgerError(f"camera capture failed with exit code {exc.returncode}") from exc
    if not target.is_file():
        raise ConceptledgerError("camera command completed but no image was created")
    return target


def clear_captures(paths: Paths, concept_id: str) -> int:
    cid = resolve_concept(paths, concept_id)
    directory = paths.capture_dir(cid)
    if not directory.exists():
        return 0
    files = [path for path in directory.rglob("*") if path.is_file()]
    shutil.rmtree(directory)
    return len(files)
