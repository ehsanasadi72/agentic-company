"""Pure metadata and exact dependency-lock primitives for the private registry.

The native authorization layer must select the visible records. Neither a
reference, a resolved lock, nor a catalog record grants installation or use.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Iterable, Literal


RegistryKind = Literal["agent", "skill", "blueprint", "routine", "tool", "mcp", "model", "evaluation", "connector"]
KINDS = frozenset({"agent", "skill", "blueprint", "routine", "tool", "mcp", "model", "evaluation", "connector"})
NAME = re.compile(r"[a-z][a-z0-9-]{0,62}[a-z0-9]|[a-z]")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}")
DIGEST = re.compile(r"[0-9a-f]{64}")
MAX_RECORDS = 256
MAX_DEPENDENCIES = 32
MAX_DEPTH = 16


class RegistryContractError(ValueError):
    """A bounded registry contract cannot be resolved safely."""


def _match(pattern: re.Pattern[str], value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _bounded_text(value: object, maximum: int, *, required: bool = False) -> bool:
    return (isinstance(value, str) and len(value) <= maximum
            and (not required or bool(value.strip()))
            and not any(ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF
                        for ch in value))


@dataclass(frozen=True, slots=True)
class RegistryRef:
    kind: RegistryKind
    namespace: str
    name: str
    version: str
    sha256: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.kind, str) or self.kind not in KINDS
            or not _match(NAME, self.namespace)
            or not _match(NAME, self.name)
            or not _match(VERSION, self.version)
            or not _match(DIGEST, self.sha256)
        ):
            raise RegistryContractError("Invalid registry reference")

    @property
    def identity(self) -> tuple[str, str, str]:
        return self.kind, self.namespace, self.name

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (*self.identity, self.version)


@dataclass(frozen=True, slots=True)
class CatalogRecord:
    workspace_id: str
    ref: RegistryRef
    title: str
    description: str
    dependencies: tuple[RegistryRef, ...] = ()

    def __post_init__(self) -> None:
        if (
            not _bounded_text(self.workspace_id, 128, required=True)
            or not isinstance(self.ref, RegistryRef)
            or not _bounded_text(self.title, 120, required=True)
            or not _bounded_text(self.description, 1000)
            or not isinstance(self.dependencies, tuple) or len(self.dependencies) > MAX_DEPENDENCIES
            or any(not isinstance(ref, RegistryRef) for ref in self.dependencies)
        ):
            raise RegistryContractError("Invalid catalog record")
        if len({ref.identity for ref in self.dependencies}) != len(self.dependencies):
            raise RegistryContractError("Duplicate dependency identity")


def _index_catalog(
    workspace_id: str,
    authorized_records: Iterable[CatalogRecord],
) -> dict[tuple[str, str, str, str], CatalogRecord]:
    if not _bounded_text(workspace_id, 128, required=True):
        raise RegistryContractError("Invalid workspace scope")
    records: dict[tuple[str, str, str, str], CatalogRecord] = {}
    for index, record in enumerate(authorized_records):
        if index >= MAX_RECORDS or not isinstance(record, CatalogRecord):
            raise RegistryContractError("Registry record limit")
        if record.workspace_id != workspace_id:
            raise RegistryContractError("Cross-workspace registry record")
        if record.ref.key in records:
            raise RegistryContractError("Duplicate registry version")
        records[record.ref.key] = record
    return records


def _resolve_indexed(
    roots: tuple[RegistryRef, ...],
    records: dict[tuple[str, str, str, str], CatalogRecord],
    *, allow_empty: bool = False,
) -> tuple[RegistryRef, ...]:
    if (not isinstance(roots, tuple) or len(roots) > MAX_DEPENDENCIES
            or (not roots and not allow_empty)
            or any(not isinstance(ref, RegistryRef) for ref in roots)):
        raise RegistryContractError("Invalid lock roots")
    if len({ref.identity for ref in roots}) != len(roots):
        raise RegistryContractError("Duplicate root identity")

    selected: dict[tuple[str, str, str], RegistryRef] = {}
    visiting: set[RegistryRef] = set()
    heights: dict[RegistryRef, int] = {}
    order: list[RegistryRef] = []

    def visit(ref: RegistryRef, depth: int) -> int:
        if depth > MAX_DEPTH:
            raise RegistryContractError("Dependency depth limit")
        if ref in visiting:
            raise RegistryContractError("Dependency cycle")
        if ref.identity in selected and selected[ref.identity] != ref:
            raise RegistryContractError("Dependency pin conflict")
        if ref in heights:
            if depth + heights[ref] - 1 > MAX_DEPTH:
                raise RegistryContractError("Dependency depth limit")
            return heights[ref]
        record = records.get(ref.key)
        if record is None or record.ref != ref:
            raise RegistryContractError("Missing or mismatched dependency pin")
        selected[ref.identity] = ref
        visiting.add(ref)
        height = 1
        for dependency in sorted(record.dependencies, key=lambda item: item.key):
            height = max(height, 1 + visit(dependency, depth + 1))
        visiting.remove(ref)
        heights[ref] = height
        order.append(ref)
        return height

    for root in sorted(roots, key=lambda item: item.key):
        visit(root, 1)
    return tuple(order)


def resolve_dependency_lock(
    workspace_id: str,
    roots: tuple[RegistryRef, ...],
    authorized_records: Iterable[CatalogRecord],
) -> tuple[RegistryRef, ...]:
    """Resolve exact pins over records already selected by native authorization.

    Fail on missing pins, digest substitution, conflicting versions, cycles or
    excessive graph size. Return a deterministic dependency-first order. A
    caller still needs reviewed installation, release and activation controls.
    """
    return _resolve_indexed(roots, _index_catalog(workspace_id, authorized_records))


@dataclass(frozen=True, slots=True)
class DependencyChange:
    identity: tuple[str, str, str]
    previous: RegistryRef | None
    proposed: RegistryRef | None


@dataclass(frozen=True, slots=True)
class RegistryUpgradePreview:
    workspace_id: str
    previous_roots: tuple[RegistryRef, ...]
    proposed_roots: tuple[RegistryRef, ...]
    previous_lock: tuple[RegistryRef, ...]
    proposed_lock: tuple[RegistryRef, ...]
    changes: tuple[DependencyChange, ...]
    affected_identities: tuple[tuple[str, str, str], ...]
    preview_sha256: str


def _pin_json(ref: RegistryRef) -> list[str]:
    return [*ref.key, ref.sha256]


def preview_registry_upgrade(
    workspace_id: str,
    previous_roots: tuple[RegistryRef, ...],
    proposed_roots: tuple[RegistryRef, ...],
    authorized_records: Iterable[CatalogRecord],
) -> RegistryUpgradePreview:
    """Describe a proposed exact installation change without applying it.

    Use one trusted, workspace-scoped catalog snapshot containing the old and
    proposed immutable revisions. A missing historical dependency fails closed.
    Both the digest and dependency edges are bound to the preview. The digest
    is not a permission, approval receipt, signature or activation token.
    Native installation must re-resolve and compare the preview in its own
    authorized transaction against current release state before writing.
    """
    records = _index_catalog(workspace_id, authorized_records)
    before = _resolve_indexed(previous_roots, records, allow_empty=True)
    after = _resolve_indexed(proposed_roots, records, allow_empty=True)
    if not before and not after:
        raise RegistryContractError("Empty installation change")
    old = {ref.identity: ref for ref in before}
    new = {ref.identity: ref for ref in after}
    changes = tuple(
        DependencyChange(identity, old.get(identity), new.get(identity))
        for identity in sorted(old.keys() | new.keys())
        if old.get(identity) != new.get(identity)
    )
    # Include reverse dependency closure over the old and proposed graphs;
    # changing a dependency may affect an unchanged root as well.
    old_roots = {ref.identity: ref for ref in previous_roots}
    new_roots = {ref.identity: ref for ref in proposed_roots}
    affected = {change.identity for change in changes}
    affected.update(identity for identity in old_roots.keys() | new_roots.keys()
                    if old_roots.get(identity) != new_roots.get(identity))
    reverse: dict[tuple[str, str, str], set[tuple[str, str, str]]] = {}
    for ref in (*before, *after):
        for dependency in records[ref.key].dependencies:
            reverse.setdefault(dependency.identity, set()).add(ref.identity)
    pending = list(affected)
    while pending:
        for dependent in reverse.get(pending.pop(), ()):
            if dependent not in affected:
                affected.add(dependent)
                pending.append(dependent)

    old_root_order = tuple(sorted(previous_roots, key=lambda ref: ref.key))
    new_root_order = tuple(sorted(proposed_roots, key=lambda ref: ref.key))
    edges = [
        [_pin_json(ref), [_pin_json(dep) for dep in sorted(records[ref.key].dependencies,
                                                         key=lambda item: item.key)]]
        for ref in sorted(set(before) | set(after), key=lambda ref: ref.key)
    ]
    canonical = json.dumps({
        "format": "agentic-company.registry-upgrade-preview.v1",
        "workspace_id": workspace_id,
        "previous_roots": [_pin_json(ref) for ref in old_root_order],
        "proposed_roots": [_pin_json(ref) for ref in new_root_order],
        "previous_lock": [_pin_json(ref) for ref in before],
        "proposed_lock": [_pin_json(ref) for ref in after],
        "edges": edges,
    }, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return RegistryUpgradePreview(
        workspace_id=workspace_id, previous_roots=old_root_order,
        proposed_roots=new_root_order, previous_lock=before, proposed_lock=after,
        changes=changes, affected_identities=tuple(sorted(affected)),
        preview_sha256=hashlib.sha256(canonical).hexdigest(),
    )
