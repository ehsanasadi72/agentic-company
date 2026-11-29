"""Staging-only WooCommerce catalog reads over the pinned HTTPS transport."""
from base64 import b64encode
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from time import monotonic
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from agentic_company.db import ProjectRow, WorkspaceRow
from agentic_company.provider_egress import ProviderEgressError, _request_https
from agentic_company.site_models import ProjectSiteLinkRow, SiteEnvironmentRow, SiteRow

KEY = re.compile(r"ck_[a-f0-9]{40}", re.ASCII)
SECRET = re.compile(r"cs_[a-f0-9]{40}", re.ASCII)
PAGE_SIZE = 20
MAX_VARIATIONS = 100


class CatalogSku(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sku: str = Field(min_length=1, max_length=100)

    @field_validator("sku")
    @classmethod
    def valid_sku(cls, value: str) -> str:
        if "," in value or any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Invalid SKU")
        value.encode("utf-8")
        return value


class CatalogRead(CatalogSku):
    expected_environment_version: int = Field(ge=1)


class ProjectCatalogRead(CatalogRead):
    expected_project_version: int = Field(ge=1)


class CatalogTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: UUID
    site_id: UUID
    environment_id: UUID
    project_version: int = Field(ge=1, strict=True)
    site_version: int = Field(ge=1, strict=True)
    environment_version: int = Field(ge=1, strict=True)


class Product(BaseModel):
    model_config = ConfigDict(strict=True)
    id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=300)
    type: str = Field(min_length=1, max_length=32)
    sku: str = Field(max_length=100)
    status: str = Field(max_length=32)
    variations: list[int] = Field(default_factory=list, max_length=1000)


class Variation(BaseModel):
    model_config = ConfigDict(strict=True)
    id: int = Field(gt=0)
    sku: str = Field(max_length=100)
    status: str = Field(max_length=32)


def agent_catalog_configured() -> bool:
    root = os.getenv("AGENTIC_COMPANY_WOO_AGENT_SECRETS_DIR")
    return bool(root and Path(root).is_absolute())


def read_credential(workspace_id: str, environment_id: str, origin: str, *, for_agent: bool = False) -> str | None:
    root = os.getenv("AGENTIC_COMPANY_WOO_AGENT_SECRETS_DIR" if for_agent else "AGENTIC_COMPANY_WOO_SECRETS_DIR")
    if not root or not Path(root).is_absolute():
        return None
    # Both path components are selected from existing UUID-backed registry rows.
    path = Path(root) / (workspace_id + "." + environment_id + ".json")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
                return None
            raw = stream.read(2049)
        if len(raw) > 2048:
            return None
        record = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        return None
    if (not isinstance(record, dict) or set(record) != {"origin", "consumer_key", "consumer_secret"}
            or record["origin"] != origin):
        return None
    key, secret = record["consumer_key"], record["consumer_secret"]
    if not (isinstance(key, str) and KEY.fullmatch(key) and isinstance(secret, str) and SECRET.fullmatch(secret)):
        return None
    return "Basic " + b64encode(f"{key}:{secret}".encode("ascii")).decode("ascii")


def agent_catalog_origin(session, workspace_id: str, target: CatalogTarget) -> str | None:
    """One statement verifies the live Project/Site/Staging binding and its versions."""
    return session.scalar(select(SiteEnvironmentRow.origin).select_from(SiteEnvironmentRow)
        .join(SiteRow, (SiteRow.id == SiteEnvironmentRow.site_id) & (SiteRow.workspace_id == workspace_id))
        .join(ProjectSiteLinkRow, (ProjectSiteLinkRow.site_id == SiteRow.id) &
              (ProjectSiteLinkRow.workspace_id == workspace_id))
        .join(ProjectRow, (ProjectRow.id == ProjectSiteLinkRow.project_id) & (ProjectRow.workspace_id == workspace_id))
        .join(WorkspaceRow, WorkspaceRow.id == workspace_id)
        .where(WorkspaceRow.archived_at.is_(None),
               ProjectRow.id == str(target.project_id), ProjectRow.status == "active",
               ProjectRow.version == target.project_version,
               SiteRow.id == str(target.site_id), SiteRow.status == "active", SiteRow.version == target.site_version,
               SiteEnvironmentRow.id == str(target.environment_id), SiteEnvironmentRow.workspace_id == workspace_id,
               SiteEnvironmentRow.kind == "staging", SiteEnvironmentRow.status == "active",
               SiteEnvironmentRow.version == target.environment_version))


def agent_catalog_snapshot(report: dict, target: CatalogTarget) -> dict:
    snapshot = {key: report[key] for key in ("status", "sku", "product", "variation_count", "observed_at")}
    snapshot["variations"] = report["variations"][:10]
    snapshot["variations_truncated"] = report["variation_count"] > len(snapshot["variations"])
    return {**snapshot, "target": target.model_dump(mode="json"), "report_sha256": report["sha256"]}


def inspect_product(origin: str, workspace_id: str, site_id: str, environment_id: str, sku: str, auth: str) -> dict:
    """One exact product lookup and at most five bounded variation GETs."""
    hostname = urlsplit(origin).hostname
    deadline = monotonic() + 15

    def collection(path, query, schema, limit):
        seconds_left = int(deadline - monotonic())
        if seconds_left < 5:
            raise ProviderEgressError("CATALOG_TIMEOUT")
        response, _ = _request_https(hostname, path + "?" + urlencode(query), "GET", None,
            {"Authorization": auth, "Accept": "application/json", "Accept-Encoding": "identity"},
            min(7, seconds_left), 64 * 1024, frozenset({"application/json"}))
        try:
            records = json.loads(response)
            if not isinstance(records, list) or len(records) > limit:
                raise ValueError("Invalid collection")
            return [schema.model_validate(item) for item in records]
        except (ValueError, RecursionError):
            raise ProviderEgressError("CATALOG_RESPONSE_INVALID") from None

    path = "/wp-json/wc/v3/products"
    products = collection(path, {"sku": sku, "per_page": 2, "_fields": "id,name,type,sku,status,variations"}, Product, 2)
    if len(products) > 1:
        if all(product.sku == sku for product in products):
            raise ProviderEgressError("CATALOG_DUPLICATE_SKU")
        raise ProviderEgressError("CATALOG_RESPONSE_INVALID")
    product = products[0] if products else None
    if product is not None and product.sku != sku:
        raise ProviderEgressError("CATALOG_RESPONSE_INVALID")

    variations = []
    if product and product.type == "variable":
        if "variations" not in product.model_fields_set:
            raise ProviderEgressError("CATALOG_RESPONSE_INVALID")
        expected = set(product.variations)
        if len(expected) != len(product.variations) or any(value <= 0 for value in expected):
            raise ProviderEgressError("CATALOG_RESPONSE_INVALID")
        target_count = min(len(expected), MAX_VARIATIONS)
        seen = set()
        for index in range(0, target_count, PAGE_SIZE):
            batch = collection(f"{path}/{product.id}/variations", {
                "page": index // PAGE_SIZE + 1, "per_page": PAGE_SIZE,
                "orderby": "id", "order": "asc", "_fields": "id,sku,status",
            }, Variation, PAGE_SIZE)
            for item in batch:
                if item.id not in expected or item.id in seen:
                    raise ProviderEgressError("CATALOG_CHANGED_DURING_READ")
                seen.add(item.id)
                variations.append(item.model_dump())
            if len(batch) != min(PAGE_SIZE, len(expected) - index):
                raise ProviderEgressError("CATALOG_CHANGED_DURING_READ")
    result = {
        "status": "found" if product else "not_found",
        "workspace_id": workspace_id, "site_id": site_id,
        "environment_id": environment_id, "origin": origin, "sku": sku,
        "product": product.model_dump(exclude={"variations"}) if product else None,
        "variations": variations,
        "variation_count": len(product.variations) if product and product.type == "variable" else 0,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }
    return seal_catalog_report(result)


def seal_catalog_report(result: dict) -> dict:
    result = {key: value for key, value in result.items() if key != "sha256"}
    serialized = json.dumps(result, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return {**result, "sha256": hashlib.sha256(serialized.encode("ascii")).hexdigest()}
