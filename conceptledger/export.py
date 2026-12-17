from __future__ import annotations

from pathlib import Path
from typing import Any

_ARTIFACT_TITLES = {
    "idea": "Idea",
    "review": "Review",
    "concept-draft": "Concept Draft",
    "concept": "Approved Concept",
}


def export_dossier(dossier: dict[str, Any]) -> str:
    title = dossier["title"] or dossier["id"]
    sections = [
        (
            f"# {title}\n\n## Metadata\n\n"
            f"- ID: `{dossier['id']}`\n"
            f"- State: {dossier['state']}\n"
            f"- Created: {dossier['created_at'] or 'unknown'}\n"
            f"- Updated: {dossier['updated_at'] or 'unknown'}\n"
            f"- Ready for planning: {'yes' if dossier.get('ready_for_planning') else 'no'}\n"
            f"- Blockers: {', '.join(dossier.get('blockers', [])) or 'none'}\n"
            f"- Warnings: {', '.join(dossier.get('warnings', [])) or 'none'}"
        )
    ]
    for name, section_title in _ARTIFACT_TITLES.items():
        path = dossier["artifacts"][name]["path"]
        if path is not None:
            content = Path(path).read_text(encoding="utf-8").rstrip()
            sections.append(f"## {section_title}\n\n{content}")
    return "\n\n".join(sections).rstrip() + "\n"
