"""Second bounded Staging effect: exact short draft summary replacement.

This is an opt-in provider contract, not WooCommerce's generic write API.
A separate field-specific credential and receipt namespace are required.
The persisted external operation owns approval and the committed send fence.
"""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import stat
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field
from agentic_company.draft_label_target import DraftTarget, MAX_REVISION, TOKEN, canonical_id, sha256
from agentic_company.model_connections import validate_url
from agentic_company.provider_egress import ProviderEgressError


class SummarySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    resource_id: str
    revision: int = Field(ge=1, le=MAX_REVISION)
    summary: str = Field(max_length=160)


class SummaryReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operation_id: str
    resource_id: str
    operation_kind: str
    previous_revision: int = Field(ge=1, lt=MAX_REVISION)
    revision: int = Field(ge=2, le=MAX_REVISION)
    summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class DraftSummaryTarget(DraftTarget):
    @classmethod
    def provisioned(cls, operation):
        directory = Path(os.getenv("AGENTIC_COMPANY_EXTERNAL_OPERATION_SECRETS_DIR", ""))
        ids = operation.workspace_id, operation.environment_id, operation.resource_id
        if not directory.is_absolute() or not all(map(canonical_id, ids)):
            return None
        if operation.tool_key != "draft.summary.set" or operation.tool_version != 1:
            return None
        try:
            if validate_url(operation.origin) != operation.origin or urlsplit(operation.origin).path:
                return None
            path = directory / f"{operation.workspace_id}.{operation.environment_id}.summary.json"
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                        or info.st_mode & 0o077 or info.st_nlink != 1):
                    return None
                raw = stream.read(2049)
            if len(raw) > 2048:
                return None
            record = json.loads(raw)
            if (not isinstance(record, dict)
                    or set(record) != {"origin", "resource_id", "operation_kind", "token"}
                    or record["origin"] != operation.origin or record["resource_id"] != operation.resource_id
                    or record["operation_kind"] != "draft.summary.set"
                    or not isinstance(record["token"], str) or not TOKEN.fullmatch(record["token"])):
                return None
            return cls(urlsplit(operation.origin).hostname, operation.resource_id, record["token"])
        except (OSError, ValueError, RecursionError):
            return None

    @property
    def path(self):
        return f"/drafts/{self.resource_id}/summary"

    def read(self):
        try:
            data = SummarySnapshot.model_validate_json(self._request("GET", self.path))
            if data.resource_id != self.resource_id:
                raise ValueError("Wrong draft")
            data.summary.encode("utf-8")
            return data
        except (ValueError, UnicodeError):
            raise ProviderEgressError("DRAFT_SUMMARY_SNAPSHOT_INVALID") from None

    def apply(self, operation_id, expected_revision, summary):
        self._request("PUT", self.path,
            body=json.dumps({"summary": summary}, ensure_ascii=True, separators=(",", ":")).encode("ascii"),
            extra={"Content-Type": "application/json", "If-Match": f'"{expected_revision}"',
                   "Idempotency-Key": operation_id})

    def verify(self, operation):
        try:
            receipt = SummaryReceipt.model_validate_json(self._request(
                "GET", f"/summary-operations/{operation.id}"))
            if (receipt.operation_id != operation.id or receipt.resource_id != operation.resource_id
                    or receipt.operation_kind != operation.tool_key
                    or receipt.previous_revision != operation.expected_revision
                    or receipt.revision != operation.expected_revision + 1
                    or receipt.summary_sha256 != sha256(operation.label)):
                raise ValueError("Wrong summary receipt")
            current = self.read()
            if (current.revision < receipt.revision
                    or (current.revision == receipt.revision and current.summary != operation.label)):
                raise ValueError("Summary readback mismatch")
        except (ValueError, UnicodeError):
            raise ProviderEgressError("DRAFT_SUMMARY_RECEIPT_INVALID") from None
        return receipt.revision, current.revision, sha256(receipt.model_dump_json())
