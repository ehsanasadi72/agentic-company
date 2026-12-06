"""Execute one granted built-in read operation inside the canonical Run scope."""
from datetime import datetime, timezone
import hashlib
import json
import time
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select, text, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from agentic_company.artifact_parsers import ArtifactParseError, extract_artifact
from agentic_company.agent_knowledge_policy import effective_knowledge
from agentic_company.db import AgentProfileRow, ConversationRow, ConversationTurnRow, KnowledgeRevisionRow, KnowledgeSourceRow, ModelRunRow
from agentic_company.model_run_calls import MAX_MODEL_CALLS
from agentic_company.project_scope import ProjectScopeError, reject_unscoped_project_tool, validate_project_run
from agentic_company.project_scope_models import ProjectRunRow
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.knowledge_search import MAX_HITS, KnowledgeSearchError, search_visible_knowledge
from agentic_company.provider_egress import ProviderEgressError, read_public_https
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from agentic_company.tool_registry import (APPROVED_HTTP_READ, ARTIFACT_EXCERPT, KNOWLEDGE_SEARCH,
                                    KNOWLEDGE_READ_KEYS, READ_TOOL_INPUTS, REPOSITORY_INSPECT, TOOLS, WOO_CATALOG_READ,
                                    WORKSPACE_READ_SCOPE, ArtifactExcerptArgs, granted_checkout_snapshot,
                                    granted_catalog_target, granted_http_url, granted_knowledge_scope,
                                    function_name, valid_read_scope)
from agentic_company.mcp_read_invocation import granted_mcp_target, current_mcp_target, call_mcp_read, McpReadError
from agentic_company.woo_catalog import agent_catalog_configured, agent_catalog_origin, agent_catalog_snapshot, inspect_product, read_credential

MAX_RESULT_BYTES = 8_000


class ToolInvocationError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def completed_read_context_is_current(session: Session, workspace_id: str, run_id: str,
                                      grant_id: str, usage_steps_json: str | None, *,
                                      project_id: str | None = None) -> bool:
    """Revalidate completed reads, including a paused Run's last safe boundary."""
    from agentic_company.native_work_policy import checked_native_work_policy
    from agentic_company.run_capabilities import validate_pinned_capabilities
    from agentic_company.chat_tool_grant import require_active_chat_grant
    from agentic_company.model_runs import ModelRunError
    from agentic_company.model_run_calls import call_rows

    try:
        run = session.get(ModelRunRow, run_id, populate_existing=True)
        if run is None or run.workspace_id != workspace_id or run.tool_grant_id != grant_id:
            return False
        paused = run.state == "paused" and run.stop_reason == "RUN_PAUSED"
        if usage_steps_json is not None and len(usage_steps_json) > 256:
            return False
        steps = json.loads(usage_steps_json) if usage_steps_json else []
        if (not isinstance(steps, list) or len(steps) > MAX_MODEL_CALLS or
                any(not isinstance(step, list) or len(step) != 2 or
                    any(type(tokens) is not int or tokens < 0 for tokens in step) for step in steps)):
            return False
        receipts = session.scalars(select(ToolInvocationRow).where(
            ToolInvocationRow.workspace_id == workspace_id,
            ToolInvocationRow.run_id == run_id,
        ).limit(MAX_MODEL_CALLS)).all()
        if paused:
            calls = call_rows(session, run)
            recorded_calls = [call for call in calls if call.state == "recorded"]
            not_sent_calls = [call for call in calls if call.state == "not_sent"]
            if (len(recorded_calls) != len(steps) or len(not_sent_calls) > 1 or
                    (not_sent_calls and (not calls or calls[-1].sequence != not_sent_calls[0].sequence)) or
                    any(call.state not in {"recorded", "not_sent"} for call in calls)):
                return False
            if steps and any(
                not call.tool_call_id or not call.tool_key or
                not call.tool_proposal_sha256 or len(call.tool_proposal_sha256) != 64
                for call in recorded_calls
            ):
                return False
            if any(call.tool_invocation_id is None for call in recorded_calls[:-1]):
                return False
            expected_ids = {call.tool_invocation_id for call in recorded_calls if call.tool_invocation_id}
            receipt_by_id = {receipt.id: receipt for receipt in receipts}
            if len(receipts) != len(expected_ids) or set(receipt_by_id) != expected_ids:
                return False
            for index, call in enumerate(recorded_calls):
                if call.tool_invocation_id is None:
                    if index != len(recorded_calls) - 1 or not_sent_calls:
                        return False
                    continue
                receipt = receipt_by_id.get(call.tool_invocation_id)
                expected_key = str(uuid5(NAMESPACE_URL, f"{run.id}:{call.tool_call_id}"))
                if (not receipt or receipt.workspace_id != workspace_id or receipt.run_id != run.id or
                        receipt.request_key != expected_key or receipt.tool_key != call.tool_key):
                    return False
        else:
            if not 1 <= len(steps) <= MAX_MODEL_CALLS or len(receipts) != len(steps) - 1:
                return False

        policy = checked_native_work_policy(run)
        if policy is not None:
            if ((str(policy.manifest.project_id) if policy.manifest.project_id else None) != project_id or
                    len(steps) > policy.model_call_limit):
                return False
            grants, _ = validate_pinned_capabilities(session, run, policy.manifest, lock=False)
            return all(
                receipt.tool_key in grants and
                _read_receipt_is_current(session, workspace_id, grants[receipt.tool_key].id, receipt, project_id)
                for receipt in receipts
            )

        grant = require_active_chat_grant(
            session, workspace_id, run.agent_id, grant_id, allow_exhausted=True)
        if grant.id != grant_id:
            return False
        return all(
            _read_receipt_is_current(session, workspace_id, grant_id, receipt, project_id)
            for receipt in receipts
        )
    except (TypeError, ValueError, HTTPException, ModelRunError, ProjectScopeError):
        return False

def _read_receipt_is_current(session, workspace_id, grant_id, receipt, project_id):
    spec = TOOLS.get(receipt.tool_key)
    if (receipt.state != "completed" or spec is None or
            receipt.grant_id != grant_id or len(receipt.result_json) > MAX_RESULT_BYTES):
        return False
    encoded = receipt.result_json.encode("utf-8")
    if len(encoded) > MAX_RESULT_BYTES or hashlib.sha256(encoded).hexdigest() != receipt.result_sha256:
        return False
    result = json.loads(receipt.result_json)
    if (not isinstance(result, dict) or result.get("tool_key") != spec.key or
            result.get("version") != spec.version or result.get("workspace_id") != workspace_id):
        return False
    if spec.key in {APPROVED_HTTP_READ.key, REPOSITORY_INSPECT.key, WOO_CATALOG_READ.key, "mcp.read"}:
        grant = session.get(ToolGrantRow, grant_id, populate_existing=True)
        if (not grant or grant.workspace_id != workspace_id or grant.tool_key != spec.key or
                grant.tool_version != spec.version or grant.state != "active"):
            return False
        if spec.key == "mcp.read":
            target = granted_mcp_target(grant.scope_json)
            expiry = grant.expires_at if grant.expires_at.tzinfo else grant.expires_at.replace(tzinfo=timezone.utc)
            return bool(target and expiry > datetime.now(timezone.utc) and current_mcp_target(session, workspace_id, target)
                        and result.get("mcp_target") == target.model_dump(mode="json") and isinstance(result.get("text"), str))
        if spec.key == APPROVED_HTTP_READ.key:
            return _valid_http_snapshot(result, granted_http_url(grant.scope_json))
        if spec.key == WOO_CATALOG_READ.key:
            target = granted_catalog_target(grant.scope_json)
            catalog = result.get("catalog")
            expiry = grant.expires_at if grant.expires_at.tzinfo else grant.expires_at.replace(tzinfo=timezone.utc)
            if (not agent_catalog_configured() or expiry <= datetime.now(timezone.utc) or
                    not target or str(target.project_id) != project_id or
                    not isinstance(catalog, dict) or
                    catalog.get("target") != target.model_dump(mode="json")):
                return False
            origin = agent_catalog_origin(session, workspace_id, target)
            return bool(origin and read_credential(workspace_id, str(target.environment_id), origin, for_agent=True))
        checkout = granted_checkout_snapshot(grant.scope_json)
        return checkout is not None and result.get("checkout") == checkout.model_dump(mode="json")
    if not isinstance(result.get("hits"), list) or len(result["hits"]) > MAX_HITS:
        return False
    grant = session.get(ToolGrantRow, grant_id, populate_existing=True)
    if not grant or grant.workspace_id != workspace_id or grant.tool_key != spec.key:
        return False
    if not effective_knowledge(session, workspace_id, grant.agent_id, project_id).permits(
            CitationClaim.model_validate(hit).source_id for hit in result["hits"]):
        return False
    if grant.scope_json != WORKSPACE_READ_SCOPE:
        knowledge = granted_knowledge_scope(grant.scope_json)
        if (not knowledge or grant.state != "active" or
                any(CitationClaim.model_validate(hit).source_id not in knowledge.source_ids for hit in result["hits"])):
            return False
    for hit in result["hits"]:
        verify_citation(session, workspace_id, None, CitationClaim.model_validate(hit))
    if "context" in result:
        context = CitationClaim.model_validate(result["context"])
        if not result["hits"] or str(context.source_id) != result["hits"][0]["source_id"]:
            return False
        verify_citation(session, workspace_id, None, context)
    if spec.key == ARTIFACT_EXCERPT.key:
        if len(result["hits"]) != 1:
            return False
        hit = result["hits"][0]
        artifact_id = session.scalar(select(KnowledgeRevisionRow.artifact_id).where(
            KnowledgeRevisionRow.workspace_id == workspace_id,
            KnowledgeRevisionRow.source_id == hit["source_id"],
            KnowledgeRevisionRow.revision == hit["revision"]))
        if not artifact_id or result.get("artifact_id") != artifact_id:
            return False
    return True


def _uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ToolInvocationError("INVALID_ID") from None


def invoke_knowledge_search(session: Session, workspace_id: str, run_id: str,
                            grant_id: str, request_key: str, args: dict,
                            *, now: datetime | None = None) -> dict:
    return invoke_workspace_read(session, workspace_id, run_id, grant_id,
                                 request_key, KNOWLEDGE_SEARCH.key, args, now=now)


def _artifact_excerpt(session: Session, workspace_id: str, args: ArtifactExcerptArgs) -> dict:
    revision = session.scalar(select(KnowledgeRevisionRow)
        .join(KnowledgeSourceRow, (KnowledgeSourceRow.id == KnowledgeRevisionRow.source_id) &
              (KnowledgeSourceRow.workspace_id == KnowledgeRevisionRow.workspace_id) &
              (KnowledgeSourceRow.current_revision == KnowledgeRevisionRow.revision))
        .where(KnowledgeSourceRow.id == str(args.source_id), KnowledgeSourceRow.workspace_id == workspace_id,
               KnowledgeSourceRow.visibility == "workspace", KnowledgeSourceRow.status == "active",
               KnowledgeRevisionRow.artifact_id.is_not(None)))
    if revision is None or args.start >= len(revision.content):
        raise ToolInvocationError("TOOL_SOURCE_UNAVAILABLE")
    end = min(args.start + args.length, len(revision.content))
    claim = CitationClaim(source_id=args.source_id, revision=revision.revision,
        content_sha256=revision.content_sha256, start=args.start, end=end,
        quote=revision.content[args.start:end])
    verify_citation(session, workspace_id, None, claim)
    return {"artifact_id": revision.artifact_id, "hits": [claim.model_dump(mode="json")]}


def _valid_http_snapshot(result: dict, approved_url: str | None) -> bool:
    quote = result.get("untrusted_excerpt")
    body_hash = result.get("body_sha256")
    return (approved_url is not None and result.get("source_url") == approved_url
        and isinstance(quote, str) and 0 < len(quote) <= 700
        and isinstance(body_hash, str) and len(body_hash) == 64
        and all(char in "0123456789abcdef" for char in body_hash))


def _http_excerpt(url: str, timeout: int) -> dict:
    try:
        content, media_type = read_public_https(url, timeout_seconds=timeout)
        parsed, parser_version = extract_artifact(content, media_type)
    except (ProviderEgressError, ArtifactParseError):
        raise ToolInvocationError("TOOL_SOURCE_UNAVAILABLE") from None
    return {
        "source_url": url, "media_type": media_type, "parser_version": parser_version,
        "body_sha256": hashlib.sha256(content).hexdigest(),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "untrusted_excerpt": parsed[:700], "truncated": len(parsed) > 700,
    }


def invoke_workspace_read(session: Session, workspace_id: str, run_id: str,
                          grant_id: str, request_key: str, tool_key: str, args: dict,
                          *, now: datetime | None = None) -> dict:
    """Charge a grant once and record a verifiable, bounded read result.

    The caller owns the transaction. A replay re-reads current Workspace-visible
    sources; stale data or a revoked grant cannot be returned from the ledger.
    """
    run_id, grant_id, request_key = _uuid(run_id), _uuid(grant_id), _uuid(request_key)
    spec = TOOLS.get(tool_key)
    if spec is None or tool_key not in READ_TOOL_INPUTS:
        raise ToolInvocationError("TOOL_PROPOSAL_INVALID")
    try:
        parsed = READ_TOOL_INPUTS[tool_key].model_validate(args)
    except (ValidationError, TypeError):
        raise ToolInvocationError("TOOL_ARGUMENTS_INVALID") from None
    now = now or datetime.now(timezone.utc)
    if session.get_bind().dialect.name == "sqlite":
        # SQLite ignores SELECT FOR UPDATE. Acquire its database writer lock
        # before reading the Run, grant, allowance or replay receipt. Retain
        # that lock through the caller's receipt/link commit or rollback.
        # An already-open stale read snapshot fails closed, not by retrying
        # a read against its old allowance.
        try:
            session.execute(update(ToolGrantRow).where(
                ToolGrantRow.workspace_id == workspace_id, ToolGrantRow.id == grant_id,
            ).values(used_calls=ToolGrantRow.used_calls).execution_options(synchronize_session=False))
        except OperationalError as error:
            if (getattr(error.orig, "sqlite_errorcode", 0) & 255) in {5, 6}:
                raise ToolInvocationError("TOOL_INVOCATION_BUSY") from None
            raise
    run = session.scalar(select(ModelRunRow).where(ModelRunRow.id == run_id,
        ModelRunRow.workspace_id == workspace_id).with_for_update().execution_options(populate_existing=True))
    if not run:
        raise ToolInvocationError("TOOL_SCOPE_DENIED")
    from agentic_company.native_work_policy import checked_native_work_policy
    from agentic_company.run_capabilities import resolve_pinned_read_grant
    from agentic_company.model_runs import ModelRunError
    try:
        policy = checked_native_work_policy(run, require_current=True)
        if policy is not None:
            from agentic_company.model_run_calls import tool_proposal_digest
            grant = resolve_pinned_read_grant(
                session, run_id, policy.manifest, policy.manifest.sha256,
                function_name(tool_key), request_key=request_key,
                proposal_sha256=tool_proposal_digest(tool_key, parsed.model_dump(mode="json")),
            )
        else:
            grant = session.scalar(select(ToolGrantRow).where(ToolGrantRow.id == grant_id,
                ToolGrantRow.workspace_id == workspace_id).with_for_update().execution_options(populate_existing=True))
    except (ModelRunError, ProjectScopeError) as error:
        raise ToolInvocationError(error.code) from None
    if not grant or grant.id != grant_id:
        raise ToolInvocationError("TOOL_SCOPE_DENIED")
    project_id = None
    try:
        if session.get(ProjectRunRow, run_id):
            caller = session.execute(select(ConversationRow.id, ConversationRow.owner_principal_id)
                .join(ConversationTurnRow, ConversationTurnRow.conversation_id == ConversationRow.id)
                .where(ConversationRow.workspace_id == workspace_id, ConversationTurnRow.workspace_id == workspace_id,
                       ConversationTurnRow.run_id == run_id)).first()
            if not caller or (policy is None and run.tool_grant_id != grant_id):
                raise ToolInvocationError("TOOL_SCOPE_DENIED")
            scope = validate_project_run(session, workspace_id, run_id, caller.id, caller.owner_principal_id, grant=grant)
            project_id = scope.project_id
        else:
            reject_unscoped_project_tool(session, workspace_id, grant)
    except ProjectScopeError:
        raise ToolInvocationError("PROJECT_TOOL_SCOPE_DENIED") from None
    agent = session.get(AgentProfileRow, run.agent_id)
    if (run.state != "dispatching" or not agent or agent.workspace_id != workspace_id or
            not agent.enabled or grant.agent_id != run.agent_id or grant.state != "active" or
            grant.tool_key != spec.key or grant.tool_version != spec.version or
            not valid_read_scope(spec.key, grant.scope_json)):
        raise ToolInvocationError("TOOL_GRANT_DENIED")
    expiry = grant.expires_at.replace(tzinfo=timezone.utc) if grant.expires_at.tzinfo is None else grant.expires_at
    if expiry <= now:
        raise ToolInvocationError("TOOL_GRANT_EXPIRED")
    request_parts = [run_id, grant_id, spec.key, spec.version, parsed.model_dump(mode="json")]
    knowledge = granted_knowledge_scope(grant.scope_json) if spec.key in KNOWLEDGE_READ_KEYS else None
    allowed_ids = None
    if spec.key in KNOWLEDGE_READ_KEYS:
        allowed_ids = effective_knowledge(session, workspace_id, run.agent_id, project_id).sources
        if knowledge:
            scope_ids = frozenset(map(str, knowledge.source_ids))
            allowed_ids = scope_ids if allowed_ids is None else allowed_ids & scope_ids
    if policy is not None and spec.key in KNOWLEDGE_READ_KEYS:
        pin = next(pin for pin in policy.manifest.capabilities if pin.tool_key == spec.key)
        if pin.knowledge_source_ids is not None:
            pinned_ids = frozenset(map(str, pin.knowledge_source_ids))
            allowed_ids = pinned_ids if allowed_ids is None else allowed_ids & pinned_ids
    if knowledge:
        if policy is None and run.tool_grant_id != grant_id:
            raise ToolInvocationError("TOOL_SCOPE_DENIED")
        request_parts.append(knowledge.model_dump(mode="json", exclude_none=True))
    approved_url = granted_http_url(grant.scope_json) if spec.key == APPROVED_HTTP_READ.key else None
    checkout = granted_checkout_snapshot(grant.scope_json) if spec.key == REPOSITORY_INSPECT.key else None
    catalog_target = granted_catalog_target(grant.scope_json) if spec.key == WOO_CATALOG_READ.key else None
    mcp_target = granted_mcp_target(grant.scope_json) if spec.key == "mcp.read" else None
    if spec.key == "mcp.read" and (not mcp_target or not current_mcp_target(session, workspace_id, mcp_target)):
        raise ToolInvocationError("TOOL_GRANT_DENIED")
    if mcp_target:
        request_parts.append(mcp_target.model_dump(mode="json"))
    if spec.key == APPROVED_HTTP_READ.key and approved_url is None:
        raise ToolInvocationError("TOOL_GRANT_DENIED")
    if approved_url:
        request_parts.append(approved_url)
    if checkout:
        request_parts.append(checkout.model_dump(mode="json"))
    if catalog_target:
        request_parts.append(catalog_target.model_dump(mode="json"))
    request_json = json.dumps(request_parts, sort_keys=True, separators=(",", ":"))
    request_sha = hashlib.sha256(request_json.encode()).hexdigest()
    prior = session.scalar(select(ToolInvocationRow).where(
        ToolInvocationRow.workspace_id == workspace_id,
        ToolInvocationRow.request_key == request_key))
    if prior and (prior.run_id != run_id or prior.grant_id != grant_id or
                  prior.request_sha256 != request_sha):
        raise ToolInvocationError("TOOL_REQUEST_CONFLICT")
    if not prior and grant.used_calls >= grant.max_calls:
        raise ToolInvocationError("TOOL_GRANT_EXHAUSTED")
    if prior and (catalog_target or mcp_target):
        if not _read_receipt_is_current(session, workspace_id, grant_id, prior, project_id):
            raise ToolInvocationError("TOOL_RESULT_STALE")
        return json.loads(prior.result_json)
    if prior and approved_url:
        if (len(prior.result_json) > MAX_RESULT_BYTES or
                hashlib.sha256(prior.result_json.encode("utf-8")).hexdigest() != prior.result_sha256):
            raise ToolInvocationError("TOOL_RESULT_STALE")
        try:
            result = json.loads(prior.result_json)
        except (TypeError, ValueError):
            raise ToolInvocationError("TOOL_RESULT_STALE") from None
        if (not isinstance(result, dict) or result.get("workspace_id") != workspace_id or
                prior.tool_key != spec.key or result.get("tool_key") != spec.key or
                result.get("version") != spec.version or not _valid_http_snapshot(result, approved_url)):
            raise ToolInvocationError("TOOL_RESULT_STALE")
        return result
    if session.bind.dialect.name == "postgresql":
        session.execute(text("SET LOCAL statement_timeout = 5000"))
    started = time.monotonic()
    try:
        if approved_url:
            data = _http_excerpt(approved_url, spec.timeout_seconds)
        elif mcp_target:
            try:
                data = call_mcp_read(session, workspace_id, mcp_target)
            except McpReadError as error:
                raise ToolInvocationError(str(error)) from None
            if expiry <= datetime.now(timezone.utc) or not current_mcp_target(session, workspace_id, mcp_target):
                raise ToolInvocationError("TOOL_RESULT_STALE")
        elif checkout:
            data = {"checkout": checkout.model_dump(mode="json"), "basis": "approved_static_checkout_snapshot"}
        elif catalog_target:
            origin = agent_catalog_origin(session, workspace_id, catalog_target)
            environment = str(catalog_target.environment_id)
            auth = read_credential(workspace_id, environment, origin, for_agent=True) if origin else None
            if not auth:
                raise ToolInvocationError("TOOL_SOURCE_UNAVAILABLE")
            try:
                report = inspect_product(origin, workspace_id, str(catalog_target.site_id), environment, parsed.sku, auth)
            except ProviderEgressError as error:
                reason = "TOOL_TIMEOUT" if error.code.endswith("TIMEOUT") else "TOOL_SOURCE_UNAVAILABLE"
                raise ToolInvocationError(reason) from None
            if (agent_catalog_origin(session, workspace_id, catalog_target) != origin or
                    read_credential(workspace_id, environment, origin, for_agent=True) != auth):
                raise ToolInvocationError("TOOL_RESULT_STALE")
            if expiry <= datetime.now(timezone.utc):
                raise ToolInvocationError("TOOL_GRANT_EXPIRED")
            data = {"catalog": agent_catalog_snapshot(report, catalog_target)}
        elif isinstance(parsed, ArtifactExcerptArgs):
            if allowed_ids is not None and str(parsed.source_id) not in allowed_ids:
                raise ToolInvocationError("TOOL_SOURCE_UNAVAILABLE")
            data = _artifact_excerpt(session, workspace_id, parsed)
        else:
            hits = search_visible_knowledge(session, workspace_id, "", parsed.query,
                                            limit=parsed.limit, workspace_only=True,
                                            source_ids=tuple(sorted(allowed_ids)) if allowed_ids is not None else None)
            data = {"hits": [hit.claim() for hit in hits]}
            try:
                previous_has_context = prior is None or "context" in json.loads(prior.result_json)
            except (TypeError, ValueError):
                raise ToolInvocationError("TOOL_RESULT_STALE") from None
            if hits and hits[0].snippet != hits[0].quote and previous_has_context:
                context = hits[0].claim(adjacent_text=True)
                verify_citation(session, workspace_id, None, CitationClaim.model_validate(context))
                data["context"] = context
    except (KnowledgeSearchError, ValidationError, HTTPException):
        raise ToolInvocationError("TOOL_SOURCE_UNAVAILABLE") from None
    if time.monotonic() - started > spec.timeout_seconds:
        raise ToolInvocationError("TOOL_TIMEOUT")
    result = {"tool_key": spec.key, "version": spec.version,
              "workspace_id": workspace_id, **data}
    result_json = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if "context" in result and len(result_json.encode("utf-8")) > MAX_RESULT_BYTES:
        del result["context"]
        result_json = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(result_json.encode("utf-8")) > MAX_RESULT_BYTES:
        raise ToolInvocationError("TOOL_RESULT_TOO_LARGE")
    result_sha = hashlib.sha256(result_json.encode("utf-8")).hexdigest()
    if prior:
        if prior.result_sha256 != result_sha or prior.result_json != result_json:
            raise ToolInvocationError("TOOL_RESULT_STALE")
        return json.loads(prior.result_json)
    row = ToolInvocationRow(id=str(uuid4()), workspace_id=workspace_id,
        run_id=run_id, grant_id=grant_id, request_key=request_key,
        tool_key=spec.key, request_sha256=request_sha,
        result_json=result_json, result_sha256=result_sha, state="completed", created_at=now)
    session.add(row)
    grant.used_calls += 1
    session.flush()
    return result
