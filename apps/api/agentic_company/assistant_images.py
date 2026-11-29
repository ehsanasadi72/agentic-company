"""Authorize and send the current message's pinned image inputs only."""
from base64 import b64encode
from hashlib import sha256

from pydantic import ValidationError
from sqlalchemy import select, text

from agentic_company.conversations import ATTACHMENT_REFS, _attachment_inventory
from agentic_company.db import ConversationMessageRow, ManagedArtifactRow
from agentic_company.managed_artifacts import IMAGE_MEDIA_TYPES, MAX_IMAGE_BYTES
from agentic_company.model_runtime_config import resolve_agent_model
from agentic_company.model_runs import ModelRunError

MAX_IMAGE_INPUT_BYTES = 4 * 1024 * 1024
DEFAULT_IMAGE_OUTPUT_TOKENS = 1024


def _manifest(raw):
    if not raw or len(raw) > 1024:
        raise ModelRunError("ATTACHMENT_INVALID")
    try:
        refs = ATTACHMENT_REFS.validate_json(raw)
    except ValidationError:
        raise ModelRunError("ATTACHMENT_INVALID") from None
    if not 1 <= len(refs) <= 4 or len({ref.artifact_id for ref in refs}) != len(refs):
        raise ModelRunError("ATTACHMENT_INVALID")
    return sha256(raw.encode()).hexdigest(), refs


def quote_assistant_images(session, conversation, turn):
    if not conversation.assistant_mode:
        return None
    message = session.get(ConversationMessageRow, turn.message_id)
    if not message or not message.attachments_json:
        return None
    if (message.workspace_id != conversation.workspace_id or message.conversation_id != conversation.id or
            message.author_principal_id != conversation.owner_principal_id):
        raise ModelRunError("ATTACHMENT_INVALID")
    digest, refs = _manifest(message.attachments_json)
    inventory = _attachment_inventory(session, conversation.workspace_id, conversation.owner_principal_id,
                                      {str(ref.artifact_id) for ref in refs})
    files = []
    for ref in refs:
        artifact = inventory.get(str(ref.artifact_id))
        if not artifact or artifact.sha256 != ref.sha256:
            raise ModelRunError("ATTACHMENT_INVALID")
        if artifact.media_type not in IMAGE_MEDIA_TYPES:
            raise ModelRunError("ATTACHMENT_TYPE_UNSUPPORTED")
        files.append(artifact)
    if sum(artifact.size_bytes for artifact in files) > MAX_IMAGE_INPUT_BYTES:
        raise ModelRunError("ATTACHMENT_INPUT_TOO_LARGE")
    config = resolve_agent_model(session, conversation.workspace_id, conversation.agent_id)
    if not config.image_input_enabled:
        raise ModelRunError("ATTACHMENT_MODEL_UNVERIFIED")
    return {"manifest_sha256": digest, "image_count": len(files)}


def load_admitted_image_parts(session, run, conversation, turn, config):
    if (not conversation.assistant_mode or not config.image_input_enabled or
            run.tool_grant_id or run.reference_claims_json):
        raise ModelRunError("ATTACHMENT_INVALID")
    message = session.get(ConversationMessageRow, turn.message_id)
    if (not message or message.workspace_id != run.workspace_id or message.conversation_id != conversation.id or
            message.author_principal_id != conversation.owner_principal_id):
        raise ModelRunError("ATTACHMENT_INVALID")
    digest, refs = _manifest(message.attachments_json)
    if digest != run.attachment_manifest_sha256:
        raise ModelRunError("ATTACHMENT_INVALID")
    if session.bind.dialect.name == "postgresql":
        rows = session.execute(text("SELECT * FROM public.agentic_company_assistant_images(:workspace, :run)"),
                               {"workspace": run.workspace_id, "run": run.id})
    else:
        rows = session.scalars(select(ManagedArtifactRow).where(
            ManagedArtifactRow.workspace_id == run.workspace_id,
            ManagedArtifactRow.owner_principal_id == conversation.owner_principal_id,
            ManagedArtifactRow.visibility == "private", ManagedArtifactRow.status == "active",
            ManagedArtifactRow.id.in_([str(ref.artifact_id) for ref in refs])))
    by_id = {row.id: row for row in rows}
    if len(by_id) != len(refs) or sum(row.size_bytes for row in by_id.values()) > MAX_IMAGE_INPUT_BYTES:
        raise ModelRunError("ATTACHMENT_INVALID")
    parts = []
    for ref in refs:
        row = by_id.get(str(ref.artifact_id))
        if (not row or row.media_type not in IMAGE_MEDIA_TYPES or row.sha256 != ref.sha256 or
                not 1 <= row.size_bytes == len(row.content) <= MAX_IMAGE_BYTES or
                sha256(row.content).hexdigest() != row.sha256):
            raise ModelRunError("ATTACHMENT_INVALID")
        url = f"data:{row.media_type};base64,{b64encode(row.content).decode('ascii')}"
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts
