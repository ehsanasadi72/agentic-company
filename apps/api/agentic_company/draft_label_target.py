"""Conditional writes to one operator-provisioned versioned Staging draft."""
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from agentic_company.model_connections import validate_url
from agentic_company.provider_egress import ProviderEgressError, _request_https
from agentic_company.tool_registry import DRAFT_LABEL_SET

TARGET_ROOT = "/agentic_company/v1"
MAX_REVISION = 2_147_483_647
TOKEN = re.compile(r"[A-Za-z0-9._~-]{32,192}", re.ASCII)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class DraftSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    resource_id: str
    revision: int = Field(ge=1, le=MAX_REVISION)
    label: str = Field(max_length=160)


class WriteReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operation_id: str
    resource_id: str
    previous_revision: int = Field(ge=1, le=MAX_REVISION - 1)
    revision: int = Field(ge=2, le=MAX_REVISION)
    label_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def canonical_id(value: str) -> bool:
    try:
        return str(UUID(value)) == value
    except (ValueError, AttributeError):
        return False


@dataclass(frozen=True)
class DraftTarget:
    hostname: str
    resource_id: str
    token: str = field(repr=False)

    @classmethod
    def provisioned(cls, operation):
        directory = Path(os.getenv("AGENTIC_COMPANY_EXTERNAL_OPERATION_SECRETS_DIR", ""))
        ids = operation.workspace_id, operation.environment_id, operation.resource_id
        if not directory.is_absolute() or not all(map(canonical_id, ids)):
            return None
        try:
            if validate_url(operation.origin) != operation.origin or urlsplit(operation.origin).path:
                return None
            path = directory / f"{operation.workspace_id}.{operation.environment_id}.json"
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or
                        info.st_mode & 0o077 or info.st_nlink != 1):
                    return None
                raw = stream.read(2049)
            if len(raw) > 2048:
                return None
            record = json.loads(raw)
            if (not isinstance(record, dict) or set(record) != {"origin", "resource_id", "token"} or
                    record["origin"] != operation.origin or record["resource_id"] != operation.resource_id or
                    not isinstance(record["token"], str) or not TOKEN.fullmatch(record["token"])):
                return None
            return cls(urlsplit(operation.origin).hostname, operation.resource_id, record["token"])
        except (OSError, ValueError, RecursionError):
            return None

    def _request(self, method, path, *, body=None, extra=None):
        return _request_https(self.hostname, TARGET_ROOT + path, method, body, {
            "Authorization": "Bearer " + self.token, "Accept": "application/json",
            "Accept-Encoding": "identity", **(extra or {}),
        }, DRAFT_LABEL_SET.timeout_seconds, 4096, frozenset({"application/json"}))[0]

    @property
    def path(self):
        return f"/drafts/{self.resource_id}/label"

    def read(self):
        try:
            data = DraftSnapshot.model_validate_json(self._request("GET", self.path))
            if data.resource_id != self.resource_id:
                raise ValueError("Wrong draft")
            data.label.encode("utf-8")
            return data
        except (ValueError, UnicodeError):
            raise ProviderEgressError("DRAFT_SNAPSHOT_INVALID") from None

    def apply(self, operation_id, expected_revision, label):
        self._request("PUT", self.path,
            body=json.dumps({"label": label}, ensure_ascii=True, separators=(",", ":")).encode("ascii"),
            extra={"Content-Type": "application/json", "If-Match": f'"{expected_revision}"',
                   "Idempotency-Key": operation_id})

    def verify(self, operation):
        try:
            receipt = WriteReceipt.model_validate_json(self._request("GET", f"/operations/{operation.id}"))
            if (receipt.operation_id != operation.id or receipt.resource_id != operation.resource_id or
                    receipt.previous_revision != operation.expected_revision or
                    receipt.revision != operation.expected_revision + 1 or
                    receipt.label_sha256 != sha256(operation.label)):
                raise ValueError("Wrong receipt")
            current = self.read()
            if (current.revision < receipt.revision or
                    (current.revision == receipt.revision and current.label != operation.label)):
                raise ValueError("Readback mismatch")
        except (ValueError, UnicodeError):
            raise ProviderEgressError("DRAFT_RECEIPT_INVALID") from None
        return receipt.revision, current.revision, sha256(receipt.model_dump_json())
