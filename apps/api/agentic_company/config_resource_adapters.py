"""Exact adapters over existing domain revisions, without copying private state."""
from uuid import NAMESPACE_URL, uuid5

from fastapi import HTTPException
from sqlalchemy import select
from agentic_company.db import OrganizationTemplateRow
from agentic_company.organization_templates import OrganizationTemplate
from agentic_company.routine_models import RoutineRow


def _identity(wid, kind, value):
    return str(uuid5(NAMESPACE_URL, f"agentic-company:{wid}:{kind}:{value}"))


def routine_ref(session, row, number):
    from agentic_company.routines import _version
    v, value, definition = _version(session, row, number)
    model = value["pins"]["model"]
    return ({"schema_version": 1, "workspace_id": row.workspace_id, "resource_kind": "routine",
             "resource_id": row.id, "revision_id": _identity(row.workspace_id, "routine-version", f"{row.id}:{number}"),
             "revision_number": number, "content_sha256": v.content_sha256},
            {"agent_id": definition.agent_id, "agent_version": model["agent_version"]})


def blueprint_ref(row):
    from agentic_company.config_repository import digest
    try:
        definition = OrganizationTemplate.model_validate_json(row.definition_json)
        if definition.name != row.name:
            raise ValueError("Name mismatch")
    except (ValueError, TypeError):
        raise HTTPException(409, "Blueprint revision integrity failed") from None
    content = {"workspace_id": row.workspace_id, "revision_id": row.id,
               "version": row.version, "definition": definition.model_dump(mode="json")}
    return ({"schema_version": 1, "workspace_id": row.workspace_id, "resource_kind": "blueprint",
             "resource_id": _identity(row.workspace_id, "blueprint", row.name), "revision_id": row.id,
             "revision_number": row.version, "content_sha256": digest(content)},
            {"skills": sorted({slug for role in definition.roles for slug in role.skills})})


def resolve_extended_ref(session, wid, ref):
    if ref.resource_kind == "routine":
        row = session.get(RoutineRow, ref.resource_id, populate_existing=True)
        if not row or row.workspace_id != wid:
            raise HTTPException(404, "Routine revision unavailable")
        actual, definition = routine_ref(session, row, ref.revision_number)
        path = f"routines/{row.id}.json"
    elif ref.resource_kind == "blueprint":
        row = session.get(OrganizationTemplateRow, ref.revision_id, populate_existing=True)
        if not row or row.workspace_id != wid:
            raise HTTPException(404, "Blueprint revision unavailable")
        actual, definition = blueprint_ref(row)
        path = f"blueprints/{actual['resource_id']}.json"
    else:
        raise HTTPException(422, "Unsupported resource kind")
    return path, actual, definition


def extended_dependencies(resources, entries, skills):
    result = []
    for path, (kind, definition) in sorted(resources.items()):
        if kind == "routine":
            agent = entries.get(f"agents/{definition['agent_id']}.json")
            if not agent or agent["revision_number"] != definition["agent_version"]:
                raise HTTPException(409, "Routine requires its pinned Agent revision")
            result.append({"path": path, "revision": agent})
        else:
            for slug in definition["skills"]:
                if slug not in skills:
                    raise HTTPException(409, "Blueprint requires exact Skill revisions")
                result.append({"path": path, "revision": skills[slug]})
    return result


def extended_refs(session, wid):
    routines = session.scalars(select(RoutineRow).where(RoutineRow.workspace_id == wid)
        .order_by(RoutineRow.id).limit(65)).all()
    templates = session.scalars(select(OrganizationTemplateRow).where(OrganizationTemplateRow.workspace_id == wid)
        .order_by(OrganizationTemplateRow.name, OrganizationTemplateRow.version.desc()).limit(65)).all()
    return {"items": [routine_ref(session, row, row.latest_version)[0] for row in routines[:64]]
                     + [blueprint_ref(row)[0] for row in templates[:64]],
            "truncated": len(routines) > 64 or len(templates) > 64}
