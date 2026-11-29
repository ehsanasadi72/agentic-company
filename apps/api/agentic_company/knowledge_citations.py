"""Validate a pinned quote against a currently readable original revision."""
import hashlib
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import KnowledgeRevisionRow, KnowledgeSourceRow


class CitationClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: UUID
    revision: int = Field(ge=1)
    content_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=1000)

    @field_validator("quote")
    @classmethod
    def valid_quote(cls, value: str) -> str:
        return valid_text(value)

    @model_validator(mode="after")
    def valid_range(self):
        if self.end <= self.start or self.end - self.start > 1000:
            raise ValueError("Invalid citation range")
        return self


def verify_citation(session: Session, workspace_id: str, actor: str | None, claim: CitationClaim) -> dict:
    """Verify a current quote; an absent actor may read only Workspace-visible sources."""
    source = session.get(KnowledgeSourceRow, str(claim.source_id), populate_existing=True)
    if (not source or source.workspace_id != workspace_id or source.status != "active" or
            (source.visibility != "workspace" and (actor is None or source.owner_principal_id != actor))):
        raise HTTPException(404, "Knowledge source not found")
    if source.current_revision != claim.revision:
        raise HTTPException(409, "Citation references an outdated revision")
    if source.indexed_revision != source.current_revision:
        raise HTTPException(503, "Knowledge index unavailable")
    revision = session.scalar(select(KnowledgeRevisionRow).where(
        KnowledgeRevisionRow.workspace_id == workspace_id,
        KnowledgeRevisionRow.source_id == source.id,
        KnowledgeRevisionRow.revision == source.current_revision))
    if not revision:
        raise HTTPException(503, "Knowledge revision unavailable")
    try:
        encoded = revision.content.encode("utf-8")
    except (AttributeError, UnicodeError):
        raise HTTPException(503, "Knowledge revision invalid") from None
    if hashlib.sha256(encoded).hexdigest() != revision.content_sha256:
        raise HTTPException(503, "Knowledge revision invalid")
    if (claim.content_sha256 != revision.content_sha256 or claim.end > len(revision.content) or
            revision.content[claim.start:claim.end] != claim.quote):
        raise HTTPException(409, "Citation does not match current source")
    return {"verified": True, "source_id": source.id, "source_title": source.title,
            "revision": revision.revision, "content_sha256": revision.content_sha256,
            "start": claim.start, "end": claim.end, "quote": claim.quote}


def register_knowledge_citation_routes(app: FastAPI, factory: sessionmaker):
    @app.post("/api/workspaces/{workspace_id}/knowledge/citations/verify")
    def verify_claim(workspace_id: str, request: Request, claim: CitationClaim):
        with factory() as session:
            return verify_citation(session, workspace_id, principal(request), claim)
