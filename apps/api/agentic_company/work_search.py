"""Read-only, bounded workspace search without private conversation indexing."""

from fastapi import FastAPI, HTTPException, Query, Request, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import (
    ManagedArtifactRow, MissionTaskRow, ProjectMissionLinkRow, ProjectTaskLinkRow, WorkspaceRow,
)
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.knowledge_search import KnowledgeSearchError, search_visible_knowledge
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.mission_delivery_models import MissionDocumentOutputRow
from agentic_company.mission_documents import _document_access
from agentic_company.project_scope import ProjectScopeError, require_project_member

CANDIDATE_LIMIT = 100
RESULT_LIMIT = 20


def _task_visible(session, workspace_id, actor, task_id, mission_id):
    projects = set(session.scalars(select(ProjectTaskLinkRow.project_id).where(
        ProjectTaskLinkRow.workspace_id == workspace_id, ProjectTaskLinkRow.task_id == task_id)))
    if mission_id:
        projects.update(session.scalars(select(ProjectMissionLinkRow.project_id).where(
            ProjectMissionLinkRow.workspace_id == workspace_id,
            ProjectMissionLinkRow.mission_id == mission_id)))
    try:
        for project_id in projects:
            require_project_member(session, workspace_id, project_id, actor)
    except ProjectScopeError:
        return False
    return True


def register_work_search_routes(app: FastAPI, factory: sessionmaker) -> None:
    @app.get("/api/workspaces/{workspace_id}/work-search")
    def work_search(workspace_id: str, request: Request, response: Response,
                    q: str = Query(min_length=1, max_length=120)):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        try:
            query = valid_text(q).strip()
            if not query:
                raise ValueError("Empty query")
        except ValueError:
            raise HTTPException(422, "Enter a non-empty valid search query") from None
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            tasks = []
            candidates = session.scalars(select(MissionTaskRow).where(
                MissionTaskRow.workspace_id == workspace_id,
                or_(MissionTaskRow.title.icontains(query, autoescape=True),
                    MissionTaskRow.expected_result.icontains(query, autoescape=True)),
            ).order_by(MissionTaskRow.created_at.desc(), MissionTaskRow.id.desc()).limit(CANDIDATE_LIMIT))
            for task in candidates:
                if not _task_visible(session, workspace_id, actor, task.id, task.mission_id):
                    continue
                tasks.append({"id": task.id, "mission_id": task.mission_id,
                              "title": task.title, "state": task.state, "version": task.version})
                if len(tasks) == RESULT_LIMIT:
                    break
            knowledge = []
            knowledge_available = True
            try:
                for hit in search_visible_knowledge(session, workspace_id, actor, query, limit=RESULT_LIMIT):
                    try:
                        knowledge.append(verify_citation(
                            session, workspace_id, actor, CitationClaim(**hit.claim())))
                    except HTTPException:
                        # A revoked or replaced source is not returned, even as a snippet.
                        continue
            except KnowledgeSearchError:
                knowledge_available = False
                knowledge = []
            documents = []
            candidates = session.scalars(select(MissionDocumentOutputRow).join(
                ManagedArtifactRow,
                (ManagedArtifactRow.id == MissionDocumentOutputRow.artifact_id) &
                (ManagedArtifactRow.workspace_id == workspace_id),
            ).where(
                MissionDocumentOutputRow.workspace_id == workspace_id,
                or_(MissionDocumentOutputRow.created_by == actor,
                    ManagedArtifactRow.visibility == "workspace"),
                or_(MissionDocumentOutputRow.title.icontains(query, autoescape=True),
                    MissionDocumentOutputRow.filename.icontains(query, autoescape=True)),
            ).order_by(MissionDocumentOutputRow.created_at.desc(),
                       MissionDocumentOutputRow.id.desc()).limit(CANDIDATE_LIMIT))
            for output in candidates:
                if not _task_visible(session, workspace_id, actor, output.task_id, output.mission_id):
                    continue
                try:
                    artifact = visible_artifact(session, workspace_id, output.artifact_id, actor)
                    if not _document_access(session, output, actor, artifact=artifact)["available"]:
                        continue
                    if artifact.sha256 != output.content_sha256 or len(verified_content(artifact)) != output.size_bytes:
                        continue
                except (HTTPException, ProjectScopeError):
                    continue
                documents.append({"id": output.id, "task_id": output.task_id,
                    "mission_id": output.mission_id, "title": output.title,
                    "filename": output.filename, "revision": output.revision,
                    "content_sha256": output.content_sha256, "artifact_id": output.artifact_id})
                if len(documents) == RESULT_LIMIT:
                    break
            # Deliberately do not expose global totals or candidate counts. This
            # is a bounded discovery view, not an exhaustive workspace index.
            return {"coverage": "bounded", "tasks": tasks, "knowledge": knowledge,
                    "knowledge_available": knowledge_available, "documents": documents}
