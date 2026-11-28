"""Workspace Site inventory and explicitly authorized staging catalog inspection."""
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import ProjectRow, WorkspaceRow
from agentic_company.model_connections import validate_url
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.site_models import ProjectSiteLinkRow, SiteEnvironmentRow, SiteRow
from agentic_company.woo_catalog import CatalogRead, ProjectCatalogRead, inspect_product, read_credential, seal_catalog_report

SITE_ROUTE = "/api/workspaces/{workspace_id}/sites"
PROJECT_SITES_ROUTE = "/api/workspaces/{workspace_id}/projects/{project_id}/sites"
Slug = Annotated[str, Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=64)]
Status = Literal["active", "archived"]


class SiteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    slug: Slug
    name: str = Field(min_length=2, max_length=100)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value.encode("utf-8")
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Invalid site name")
        return value


class SiteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    status: Status


class EnvironmentObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform_version: str = Field(default="", max_length=32, pattern=r"^[a-zA-Z0-9.+-]*$")
    commerce_version: str = Field(default="", max_length=32, pattern=r"^[a-zA-Z0-9.+-]*$")
    theme_version: str = Field(default="", max_length=32, pattern=r"^[a-zA-Z0-9.+-]*$")
    observed_at: AwareDatetime | None = None

    @field_validator("observed_at")
    @classmethod
    def utc_observation(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value else None


class EnvironmentCreate(EnvironmentObservation):
    slug: Slug
    kind: Literal["staging", "production"]
    origin: str = Field(max_length=253)

    @field_validator("origin")
    @classmethod
    def https_origin(cls, value: str) -> str:
        canonical = validate_url(value)
        parts = urlsplit(canonical)
        host = parts.hostname
        if (not host or not host.isascii() or "." not in host
                or value not in {"https://" + host, "https://" + host + "/"}
                or any(not 1 <= len(label) <= 63 or label.startswith("-") or label.endswith("-")
                       or not label.replace("-", "").isalnum() for label in host.split("."))):
            raise ValueError("Use a canonical public HTTPS hostname")
        return canonical


class EnvironmentUpdate(EnvironmentObservation):
    expected_version: int = Field(ge=1)
    status: Status


class EnvironmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    site_id: str
    slug: str
    kind: str
    origin: str
    platform_version: str
    commerce_version: str
    theme_version: str
    observed_at: datetime | None
    status: str
    version: int

    @field_validator("observed_at")
    @classmethod
    def stored_observation(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


class SiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    slug: str
    name: str
    status: str
    version: int


def _row(session, model, workspace_id, object_id, message):
    result = session.get(model, str(object_id))
    if result is None or result.workspace_id != workspace_id:
        raise HTTPException(404, message)
    return result


def _environment(session, workspace_id, site_id, environment_id):
    row = _row(session, SiteEnvironmentRow, workspace_id, environment_id, "Site environment not found")
    if row.site_id != str(site_id):
        raise HTTPException(404, "Site environment not found")
    return row


def _catalog_target(session, workspace_id, site_id, environment_id):
    site = _row(session, SiteRow, workspace_id, site_id, "Site not found")
    environment = _environment(session, workspace_id, site_id, environment_id)
    if environment.kind != "staging":
        raise HTTPException(403, "Catalog inspection is available on Staging")
    if site.status != "active" or environment.status != "active":
        raise HTTPException(409, "The catalog target is archived")
    return site, environment


def _catalog_project(session, workspace_id, project_id, site_id):
    project = _row(session, ProjectRow, workspace_id, project_id, "Project not found")
    if not session.get(ProjectSiteLinkRow, (workspace_id, project.id, str(site_id))):
        raise HTTPException(404, "Site is not linked to this Project")
    if project.status != "active":
        raise HTTPException(409, "The catalog Project is archived")
    return project


def _save_version(session, model, row, values, version):
    result = session.execute(update(model).where(model.workspace_id == row.workspace_id,
        model.id == row.id, model.version == version).values(**values, version=model.version + 1))
    if not result.rowcount:
        raise HTTPException(409, "Registry record changed. Refresh and review the target.")
    session.commit()
    session.refresh(row)
    return row


def _same_site(row, payload):
    return row.name == payload.name


def _same_environment(row, payload):
    return row.kind == payload.kind and row.origin == payload.origin


def _create(session, query, row, payload, matches):
    existing = session.scalar(query)
    if existing is None:
        session.add(row)
        try:
            session.commit()
            session.refresh(row)
            return row
        except IntegrityError:
            session.rollback()
            existing = session.scalar(query)
    if existing and matches(existing, payload):
        return existing
    raise HTTPException(409, "Registry identifier or origin already exists with different content")


def _inventory(session, rows, limit):
    page = rows[:limit]
    environments = session.scalars(select(SiteEnvironmentRow).where(
        SiteEnvironmentRow.workspace_id == page[0].workspace_id,
        SiteEnvironmentRow.site_id.in_([site.id for site in page]),
    ).order_by(SiteEnvironmentRow.slug)).all() if page else []
    grouped = {site.id: [] for site in page}
    for environment in environments:
        grouped[environment.site_id].append(EnvironmentRead.model_validate(environment))
    return {"items": [{**SiteRead.model_validate(row).model_dump(), "environments": grouped[row.id]} for row in page],
            "next_cursor": page[-1].slug if len(rows) > limit else None}


def register_site_routes(app: FastAPI, factory: sessionmaker) -> None:
    envs = SITE_ROUTE + "/{site_id}/environments"
    environment_path = envs + "/{environment_id}"
    catalog_path = environment_path + "/catalog"
    project_catalog_path = PROJECT_SITES_ROUTE + "/{site_id}/environments/{environment_id}/catalog"

    @app.get(SITE_ROUTE)
    def list_sites(workspace_id: str, limit: int = Query(default=50, ge=1, le=100), after: Slug | None = None):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            query = select(SiteRow).where(SiteRow.workspace_id == workspace_id)
            if after:
                query = query.where(SiteRow.slug > after)
            return _inventory(session, session.scalars(query.order_by(SiteRow.slug).limit(limit + 1)).all(), limit)

    @app.post(SITE_ROUTE, response_model=SiteRead, status_code=201)
    def create_site(workspace_id: str, payload: SiteCreate):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            query = select(SiteRow).where(SiteRow.workspace_id == workspace_id, SiteRow.slug == payload.slug)
            return _create(session, query, SiteRow(workspace_id=workspace_id, **payload.model_dump()),
                           payload, _same_site)

    @app.patch(SITE_ROUTE + "/{site_id}", response_model=SiteRead)
    def update_site(workspace_id: str, site_id: UUID, payload: SiteUpdate):
        with factory() as session:
            row = _row(session, SiteRow, workspace_id, site_id, "Site not found")
            return _save_version(session, SiteRow, row, {"status": payload.status}, payload.expected_version)

    @app.post(envs, response_model=EnvironmentRead, status_code=201)
    def create_environment(workspace_id: str, site_id: UUID, payload: EnvironmentCreate):
        with factory() as session:
            site = _row(session, SiteRow, workspace_id, site_id, "Site not found")
            if site.status != "active":
                raise HTTPException(409, "Site is archived")
            query = select(SiteEnvironmentRow).where(SiteEnvironmentRow.workspace_id == workspace_id,
                SiteEnvironmentRow.site_id == site.id, SiteEnvironmentRow.slug == payload.slug)
            return _create(session, query, SiteEnvironmentRow(workspace_id=workspace_id, site_id=site.id,
                           **payload.model_dump()), payload, _same_environment)

    @app.patch(environment_path, response_model=EnvironmentRead)
    def update_environment(workspace_id: str, site_id: UUID, environment_id: UUID, payload: EnvironmentUpdate):
        with factory() as session:
            row = _environment(session, workspace_id, site_id, environment_id)
            return _save_version(session, SiteEnvironmentRow, row,
                                 payload.model_dump(exclude={"expected_version"}, exclude_unset=True),
                                 payload.expected_version)

    @app.get(PROJECT_SITES_ROUTE)
    def project_sites(workspace_id: str, project_id: UUID, limit: int = Query(default=50, ge=1, le=100),
                      after: Slug | None = None):
        with factory() as session:
            project = _row(session, ProjectRow, workspace_id, project_id, "Project not found")
            query = select(SiteRow).join(ProjectSiteLinkRow,
                (ProjectSiteLinkRow.workspace_id == SiteRow.workspace_id) &
                (ProjectSiteLinkRow.site_id == SiteRow.id)).where(
                    SiteRow.workspace_id == workspace_id, ProjectSiteLinkRow.project_id == project.id)
            if after:
                query = query.where(SiteRow.slug > after)
            return _inventory(session, session.scalars(query.order_by(SiteRow.slug).limit(limit + 1)).all(), limit)

    @app.put(PROJECT_SITES_ROUTE + "/{site_id}")
    def link_site(workspace_id: str, project_id: UUID, site_id: UUID):
        with factory() as session:
            project = _row(session, ProjectRow, workspace_id, project_id, "Project not found")
            site = _row(session, SiteRow, workspace_id, site_id, "Site not found")
            if project.status != "active" or site.status != "active":
                raise HTTPException(409, "Project and Site must be active")
            key = (workspace_id, project.id, site.id)
            if not session.get(ProjectSiteLinkRow, key):
                session.add(ProjectSiteLinkRow(workspace_id=workspace_id, project_id=project.id, site_id=site.id))
                try:
                    session.commit()
                except IntegrityError:
                    session.rollback()
                    if not session.get(ProjectSiteLinkRow, key):
                        raise HTTPException(409, "Site link could not be saved") from None
            return {"linked": True}

    @app.delete(PROJECT_SITES_ROUTE + "/{site_id}", status_code=204)
    def unlink_site(workspace_id: str, project_id: UUID, site_id: UUID):
        with factory() as session:
            project = _row(session, ProjectRow, workspace_id, project_id, "Project not found")
            site = _row(session, SiteRow, workspace_id, site_id, "Site not found")
            session.execute(delete(ProjectSiteLinkRow).where(ProjectSiteLinkRow.workspace_id == workspace_id,
                ProjectSiteLinkRow.project_id == project.id, ProjectSiteLinkRow.site_id == site.id))
            session.commit()
            return Response(status_code=204)

    @app.get(catalog_path)
    def catalog_status(workspace_id: str, site_id: UUID, environment_id: UUID):
        with factory() as session:
            _, environment = _catalog_target(session, workspace_id, site_id, environment_id)
            auth = read_credential(workspace_id, environment.id, environment.origin)
            return {"status": "configured" if auth else "unconfigured"}

    @app.post(catalog_path)
    def read_catalog(workspace_id: str, site_id: UUID, environment_id: UUID, payload: CatalogRead, request: Request):
        return lookup_catalog(workspace_id, site_id, environment_id, payload, request)

    @app.get(project_catalog_path)
    def project_catalog_status(workspace_id: str, project_id: UUID, site_id: UUID, environment_id: UUID):
        with factory() as session:
            _catalog_project(session, workspace_id, project_id, site_id)
            _, environment = _catalog_target(session, workspace_id, site_id, environment_id)
            auth = read_credential(workspace_id, environment.id, environment.origin)
            return {"status": "configured" if auth else "unconfigured"}

    @app.post(project_catalog_path)
    def read_project_catalog(workspace_id: str, project_id: UUID, site_id: UUID, environment_id: UUID,
                             payload: ProjectCatalogRead, request: Request):
        return lookup_catalog(workspace_id, site_id, environment_id, payload, request,
                              project_id=project_id, project_version=payload.expected_project_version)

    def lookup_catalog(workspace_id, site_id, environment_id, payload, request, *, project_id=None, project_version=None):
        with factory() as session:
            if project_id:
                project = _catalog_project(session, workspace_id, project_id, site_id)
                if project.version != project_version:
                    raise HTTPException(409, "Project changed. Refresh and review the target.")
            site, environment = _catalog_target(session, workspace_id, site_id, environment_id)
            if environment.version != payload.expected_environment_version:
                raise HTTPException(409, "Environment changed. Refresh and review the target.")
            site_version, origin = site.version, environment.origin
        auth = read_credential(workspace_id, str(environment_id), origin)
        if auth is None:
            raise HTTPException(409, "The Staging catalog connection is unconfigured")
        security = app.state.security
        security.rate_limit(str(environment_id), "woocommerce-catalog", 6)
        security.audit(request, "woocommerce_catalog_requested", 0)
        try:
            evidence = inspect_product(origin, workspace_id, str(site_id), str(environment_id), payload.sku, auth)
        except ProviderEgressError as error:
            if error.http_status in (401, 403):
                raise HTTPException(502, "WooCommerce rejected the catalog credentials or the Staging access gate denied them.") from None
            if error.http_status == 429:
                raise HTTPException(429, "WooCommerce rate limit reached. Wait before trying again.") from None
            if error.code == "CATALOG_DUPLICATE_SKU":
                raise HTTPException(409, "Multiple products matched the exact SKU") from None
            if error.code == "CATALOG_CHANGED_DURING_READ":
                raise HTTPException(409, "Variations changed during the lookup. Review the product before trying again.") from None
            if error.code.endswith("TIMEOUT"):
                raise HTTPException(504, "The Staging catalog lookup timed out") from None
            raise HTTPException(502, "Staging did not return a usable WooCommerce catalog response") from None
        with factory() as session:
            site, environment = _catalog_target(session, workspace_id, site_id, environment_id)
            if project_id and _catalog_project(session, workspace_id, project_id, site_id).version != project_version:
                raise HTTPException(409, "Project changed during the catalog lookup")
            if (session.get(WorkspaceRow, workspace_id).archived_at is not None or site.version != site_version
                    or environment.version != payload.expected_environment_version):
                raise HTTPException(409, "Target changed during the catalog lookup")
        if read_credential(workspace_id, str(environment_id), origin) != auth:
            raise HTTPException(409, "Catalog credentials changed during the lookup")
        security.audit(request, "woocommerce_catalog_completed", 200)
        if project_id:
            return seal_catalog_report({**evidence,
                "project_id": str(project_id), "project_version": project_version,
                "environment_version": payload.expected_environment_version})
        return evidence
