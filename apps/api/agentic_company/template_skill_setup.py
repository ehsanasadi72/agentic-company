"""Read-only, Workspace-scoped setup warnings for declared template Skills."""
from agentic_company.db import ActiveSkillRow, SkillRevisionRow


def unavailable_skill_warnings(session, workspace_id: str, slugs: list[str]) -> list[str]:
    from agentic_company.skills_api import revision_integrity

    warnings = []
    for slug in dict.fromkeys(slugs):
        pointer = session.get(ActiveSkillRow, (workspace_id, slug), populate_existing=True)
        if pointer is None or not pointer.revision_id:
            warnings.append(f"Activate Skill '{slug}' in this Workspace before execution")
            continue
        revision = session.get(SkillRevisionRow, pointer.revision_id, populate_existing=True)
        if (revision is None or revision.workspace_id != workspace_id or revision.slug != slug or
                revision.evaluation_state != "schema_valid" or not revision_integrity(revision)):
            warnings.append(f"Review and activate a valid Skill '{slug}' in this Workspace before execution")
    return warnings
