"""Build private, bounded conversation context without authorizing inference.

Only saved human messages exist today. This module does not fabricate assistant
messages, count model tokens, include external resources, or call a provider.
The caller must separately authorize current workspace membership at run time.
"""
from dataclasses import dataclass, field
import hashlib
import json
import os
from sqlalchemy import select
from sqlalchemy.orm import Session
from agentic_company.db import ConversationMessageRow, ConversationRow
from agentic_company.oidc import SecuritySettings, origin
from agentic_company.security import principal_id
from agentic_company.security_models import WorkspaceMemberRow


@dataclass(frozen=True)
class ConversationAuthoritySettings:
    """Worker-side membership policy; no OIDC client credential is required."""
    mode: str
    issuer: str = ""
    admin_subjects: frozenset[str] = frozenset()

    @classmethod
    def from_env(cls):
        return cls(os.getenv("AGENTIC_COMPANY_SECURITY_MODE", "local"),
                   os.getenv("AGENTIC_COMPANY_OIDC_ISSUER", ""),
                   frozenset(value.strip() for value in
                       os.getenv("AGENTIC_COMPANY_OIDC_ADMIN_SUBJECTS", "").split(",") if value.strip()))

    def validate(self):
        if self.mode == "local":
            return
        if self.mode != "oidc" or not self.issuer or not self.admin_subjects:
            raise RuntimeError("Conversation worker authority is not configured")
        try:
            origin(self.issuer)
        except ValueError:
            raise RuntimeError("Conversation worker issuer is invalid") from None

MAX_MESSAGES = 100
MAX_UTF8_BYTES = 60_000
EXPANDED_MAX_MESSAGES = 400
EXPANDED_MAX_UTF8_BYTES = 1_000_000


class ConversationContextError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ContextMessage:
    sequence: int
    content: str = field(repr=False)


@dataclass(frozen=True)
class ConversationContext:
    workspace_id: str
    conversation_id: str
    through_message_id: str
    through_sequence: int
    message_count: int
    utf8_bytes: int
    sha256: str
    messages: tuple[ContextMessage, ...] = field(repr=False)

    def snapshot(self) -> dict:
        return {'workspace_id':self.workspace_id,'conversation_id':self.conversation_id,
                'through_message_id':self.through_message_id,'through_sequence':self.through_sequence,
                'message_count':self.message_count,'utf8_bytes':self.utf8_bytes,'sha256':self.sha256,
                'token_bound_verified':False,'assistant_history_available':False}


def build_conversation_context(session: Session, workspace_id: str, conversation_id: str,
                               owner_principal_id: str, through_message_id: str, *, expanded: bool = False) -> ConversationContext:
    """Fail closed on wrong owner/scope, missing cutoff, oversize or invalid text."""
    conv=session.get(ConversationRow,conversation_id)
    if not conv or conv.workspace_id!=workspace_id or conv.owner_principal_id!=owner_principal_id:
        raise ConversationContextError('CONVERSATION_NOT_FOUND')
    cutoff=session.get(ConversationMessageRow,through_message_id)
    if (not cutoff or cutoff.workspace_id!=workspace_id or cutoff.conversation_id!=conversation_id or
            cutoff.author_principal_id!=owner_principal_id):
        raise ConversationContextError('MESSAGE_NOT_FOUND')
    max_messages = EXPANDED_MAX_MESSAGES if expanded else MAX_MESSAGES
    max_bytes = EXPANDED_MAX_UTF8_BYTES if expanded else MAX_UTF8_BYTES
    rows=list(session.scalars(select(ConversationMessageRow).where(
        ConversationMessageRow.workspace_id==workspace_id,ConversationMessageRow.conversation_id==conversation_id,
        ConversationMessageRow.sequence<=cutoff.sequence).order_by(ConversationMessageRow.sequence).limit(max_messages+1)))
    if len(rows)>max_messages:
        raise ConversationContextError('CONTEXT_MESSAGE_LIMIT')
    if (not rows or rows[-1].id!=cutoff.id or cutoff.sequence!=len(rows) or
            any(row.author_principal_id!=owner_principal_id or row.sequence!=index
                for index,row in enumerate(rows,1))):
        raise ConversationContextError('CONTEXT_INVALID')
    try:
        size=sum(len(row.content.encode('utf-8')) for row in rows)
        if any('\x00' in row.content for row in rows):raise ValueError('Invalid text')
    except (UnicodeError,ValueError,AttributeError):
        raise ConversationContextError('CONTEXT_INVALID') from None
    if size>max_bytes:
        raise ConversationContextError('CONTEXT_BYTE_LIMIT')
    canonical={'workspace_id':workspace_id,'conversation_id':conversation_id,'through_message_id':through_message_id,
               'messages':[[row.sequence,row.content] for row in rows]}
    digest=hashlib.sha256(json.dumps(canonical,ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()
    return ConversationContext(workspace_id=workspace_id,conversation_id=conversation_id,through_message_id=through_message_id,
        through_sequence=cutoff.sequence,message_count=len(rows),utf8_bytes=size,sha256=digest,
        messages=tuple(ContextMessage(sequence=row.sequence,content=row.content) for row in rows))


def reauthorize_context_owner(session: Session, settings: SecuritySettings, actor_principal_id: str,
                              workspace_id: str) -> None:
    """Recheck current authority before building private context in a clean transaction.

    Actor ID must originate from a previously authenticated principal, never from
    request text. On PostgreSQL membership rows remain locked until commit; this
    does not cancel a request after commit or authorize a provider call.
    """
    if session.new or session.dirty or session.deleted:
        raise ConversationContextError('AUTH_REQUIRES_CLEAN_SESSION')
    session.expire_all()
    try:
        settings.validate()
    except RuntimeError:
        raise ConversationContextError('SECURITY_CONFIGURATION_INVALID') from None
    if settings.mode == 'local':
        if actor_principal_id != 'local-operator':
            raise ConversationContextError('MEMBERSHIP_REQUIRED')
    else:
        admins={principal_id(settings.issuer,subject) for subject in settings.admin_subjects}
        if actor_principal_id not in admins:
            membership=session.scalar(select(WorkspaceMemberRow).where(
                WorkspaceMemberRow.workspace_id==workspace_id,WorkspaceMemberRow.principal_id==actor_principal_id)
                .with_for_update().execution_options(populate_existing=True))
            if not membership or membership.role not in {'admin','editor'}:
                raise ConversationContextError('MEMBERSHIP_REQUIRED')



def reauthorize_and_build_context(session: Session, settings: SecuritySettings, actor_principal_id: str,
                                  workspace_id: str, conversation_id: str, through_message_id: str) -> ConversationContext:
    reauthorize_context_owner(session, settings, actor_principal_id, workspace_id)
    return build_conversation_context(session, workspace_id, conversation_id, actor_principal_id, through_message_id)
