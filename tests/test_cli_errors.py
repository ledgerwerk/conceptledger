from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conceptledger.project import init_project, load_paths
from conceptledger.store import new_concept, write_artifact


def _project(tmp_path: Path, monkeypatch) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    init_project(project, external_root="../ledger")
    return project


def _run_cli(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    source_root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(source_root) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "conceptledger", *args],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_list_renders_an_empty_inventory(tmp_path: Path, monkeypatch) -> None:
    project = _project(tmp_path, monkeypatch)

    result = _run_cli(project, "list")

    assert result.returncode == 0
    assert "ID" in result.stdout
    assert "error:" not in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("command", ["view", "context"])
def test_empty_concept_errors_are_single_line_without_tracebacks(
    tmp_path: Path, monkeypatch, command: str
) -> None:
    project = _project(tmp_path, monkeypatch)

    result = _run_cli(project, command)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "error: no concepts exist; run 'conceptledger new'\n"
    assert "Traceback" not in result.stderr


def test_empty_status_is_helpful_without_concepts(tmp_path: Path, monkeypatch) -> None:
    project = _project(tmp_path, monkeypatch)

    result = _run_cli(project, "status")

    assert result.returncode == 0
    assert result.stdout == "No concepts exist. Create one with `conceptledger new`.\n"
    assert result.stderr == ""


def test_concept_approve_echo_preserves_bracketed_text(tmp_path: Path, monkeypatch) -> None:
    project = _project(tmp_path, monkeypatch)
    paths = load_paths(project, initialize_work=True)
    concept_id = new_concept(paths, title="Concept echo")
    write_artifact(paths, concept_id, "idea", "Keep the idea current.\n")
    write_artifact(
        paths, concept_id, "review", "Review the current source.\n", record_revision=True
    )
    write_artifact(paths, concept_id, "concept-draft", "Keep [selector] literally.\n")

    result = _run_cli(project, "concept", "approve", "--yes")

    assert result.returncode == 0
    assert "Keep [selector] literally.\n" in result.stdout
    assert "Keep literally." not in result.stdout


@pytest.mark.parametrize(
    ("args", "filename"),
    [
        (("concept", "path", "--draft"), "concept.draft.md"),
        (("concept", "path"), "concept.md"),
    ],
)
def test_concept_path_rejects_missing_artifacts(
    tmp_path: Path, monkeypatch, args: tuple[str, ...], filename: str
) -> None:
    project = _project(tmp_path, monkeypatch)
    paths = load_paths(project, initialize_work=True)
    new_concept(paths)

    result = _run_cli(project, *args)

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == f"error: {filename} does not exist\n"


def test_json_errors_are_structured(tmp_path: Path, monkeypatch) -> None:
    project = _project(tmp_path, monkeypatch)
    result = _run_cli(project, "--json", "context", "missing-concept")

    assert result.returncode == 1
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "schema_version": 1,
        "error": {
            "code": "concept-not-found",
            "message": "concept not found: missing-concept",
        },
    }
