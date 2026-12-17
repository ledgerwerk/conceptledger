from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from conceptledger import cli
from conceptledger.context import build_dossier
from conceptledger.export import export_dossier
from conceptledger.models import Paths
from conceptledger.store import approve_concept, new_concept, write_artifact


def _paths(tmp_path: Path) -> Paths:
    data = tmp_path / "data"
    work = tmp_path / "work"
    data.mkdir()
    work.mkdir()
    return Paths(tmp_path, tmp_path / "config.toml", data, work)


def test_export_contains_full_existing_artifacts_in_lifecycle_order(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Export test")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nFull idea content.\n")
    write_artifact(paths, concept_id, "review", "# Review\n\nFull review content.\n")
    write_artifact(paths, concept_id, "concept-draft", "# Concept\n\nFull concept content.\n")
    approve_concept(paths, concept_id)

    markdown = export_dossier(build_dossier(paths))

    assert markdown.startswith("# Export test\n\n## Metadata")
    headings = ["## Idea", "## Review", "## Concept Draft", "## Approved Concept"]
    assert [markdown.index(heading) for heading in headings] == sorted(
        markdown.index(heading) for heading in headings
    )
    assert "Full idea content." in markdown
    assert "Full review content." in markdown
    assert "Full concept content." in markdown
    assert "Drift" not in markdown
    assert "Ready for planning: yes" in markdown
    assert "Blockers: none" in markdown
    assert "Warnings: source-revision-unknown" in markdown
    assert str(paths.concept_dir(concept_id)) not in markdown
    assert "Next actions" not in markdown
    assert "next_actions" not in markdown


def test_export_omits_missing_artifact_sections(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Partial export")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nOnly artifact.\n")

    markdown = export_dossier(build_dossier(paths))

    assert "## Idea" in markdown
    assert "Only artifact." in markdown
    assert "## Review" not in markdown
    assert "## Concept Draft" not in markdown
    assert "Ready for planning: no" in markdown
    assert "Blockers: review-missing" in markdown
    assert "## Approved Concept" not in markdown


def test_export_cli_writes_markdown_to_stdout_or_file(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="CLI export")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nExported from CLI.\n")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    stdout_result = runner.invoke(cli.app, ["export"])
    target = tmp_path / "dossier.md"
    file_result = runner.invoke(cli.app, ["export", "--file", str(target)])

    assert stdout_result.exit_code == 0, stdout_result.output
    assert file_result.exit_code == 0, file_result.output
    assert stdout_result.output.startswith("# CLI export")
    assert target.read_text(encoding="utf-8") == stdout_result.output
