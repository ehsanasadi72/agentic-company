"""Record actual private-run admission identity; never invent legacy history."""
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select
from agentic_company.agent_revision_codec import canonical_json
from agentic_company.db import AgentProfileRow
from agentic_company.model_runs import ModelRunError
from agentic_company.resource_history import agent_ref, record_profile_revision, skill_ref
from agentic_company.version_control_models import NativeRunConfigurationPinRow


def record_admission_pin(session, run, skills):
    try:
        config = json.loads(run.config_snapshot_json)
        agent = session.scalar(select(AgentProfileRow).where(
            AgentProfileRow.workspace_id == run.workspace_id, AgentProfileRow.id == run.agent_id
        ).with_for_update().execution_options(populate_existing=True))
        if not agent or agent.version != config["agent_version"]:
            raise ValueError("Agent changed")
        # Only capture the profile at actual admission, never reconstruct an older Run.
        revision = record_profile_revision(session, agent, actor=None, reason="baseline")
        value = {"schema_version": 1, "workspace_id": run.workspace_id, "run_id": run.id,
                 "agent": agent_ref(revision), "skills": [skill_ref(row) for row, _, _ in skills.revisions],
                 "configuration_sha256": hashlib.sha256(run.config_snapshot_json.encode()).hexdigest(),
                 "skill_pins_sha256": hashlib.sha256((run.prompt_skill_pins_json or "").encode()).hexdigest()}
        raw = canonical_json(value).decode()
        sha = hashlib.sha256(raw.encode()).hexdigest()
        existing = session.get(NativeRunConfigurationPinRow, (run.workspace_id, run.id))
        if existing:
            if existing.content_sha256 != sha or existing.content_json != raw:
                raise ValueError("Admission pin changed")
        else:
            session.add(NativeRunConfigurationPinRow(workspace_id=run.workspace_id, run_id=run.id,
                                                      content_json=raw, content_sha256=sha))
    except (HTTPException, ValueError, KeyError, TypeError, AttributeError):
        raise ModelRunError("CONFIGURATION_ADMISSION_PIN_CHANGED") from None


def inspect_admission_pin(session, run):
    row = session.get(NativeRunConfigurationPinRow, (run.workspace_id, run.id))
    if not row:
        return None
    try:
        value = json.loads(row.content_json)
        if (hashlib.sha256(row.content_json.encode()).hexdigest() != row.content_sha256
            or canonical_json(value).decode() != row.content_json
            or value["workspace_id"] != run.workspace_id or value["run_id"] != run.id
            or value["configuration_sha256"] != hashlib.sha256(run.config_snapshot_json.encode()).hexdigest()
            or value["skill_pins_sha256"] != hashlib.sha256((run.prompt_skill_pins_json or "").encode()).hexdigest()):
            raise ValueError("Pin integrity")
    except (ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(409, "Run configuration provenance unavailable") from None
    return {"sha256": row.content_sha256, "identity": value}
