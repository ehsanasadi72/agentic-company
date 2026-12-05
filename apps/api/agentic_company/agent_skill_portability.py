"""Conservative Agent Skills directory interchange over bounded, inert ZIP bytes.

The external format is selected explicitly; malformed native archives never
fall back to this parser. The computed manifest digest is local provenance,
not an upstream signature, capability grant or license verification.
"""
from __future__ import annotations

from dataclasses import dataclass
import io
import json
import re
import stat
import zipfile
import zlib

import yaml
from yaml.nodes import MappingNode, ScalarNode
from yaml.tokens import AliasToken, AnchorToken, DirectiveToken, TagToken

from agentic_company.m6_skill_archive import (
    MAX_ARCHIVE, MAX_FILE, MAX_FILES, MAX_TOTAL, SKILL, WINDOWS_DEVICES,
    SkillArchiveError, _canonical, _hash, _metadata, _path,
)

NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?")
FIELDS = frozenset({"name", "description", "license", "compatibility", "metadata", "allowed-tools"})
LICENSE_FILES = frozenset({"LICENSE", "LICENSE.txt", "LICENSE.md"})
MAX_HEADER = 16 * 1024
STR = "tag:yaml.org,2002:str"
MAP = "tag:yaml.org,2002:map"


@dataclass(frozen=True, slots=True)
class AgentSkillPackage:
    name: str
    version: str
    license: str
    provenance: str
    content_sha256: str
    files: tuple[tuple[str, bytes], ...]
    frontmatter: dict
    body: str


def _name(value):
    if (not isinstance(value, str) or not NAME.fullmatch(value)
            or "--" in value or value in WINDOWS_DEVICES):
        raise SkillArchiveError("Unsupported Agent Skills directory name")
    return value


def _string(node, maximum):
    if not isinstance(node, ScalarNode) or node.tag != STR:
        raise SkillArchiveError("Agent Skills metadata must contain strings")
    value = node.value
    if (not 1 <= len(value.strip()) <= maximum or len(value) > maximum
            or any(ord(ch) < 32 and ch not in "\n\t" or ord(ch) == 127
                   or 0xD800 <= ord(ch) <= 0xDFFF for ch in value)):
        raise SkillArchiveError("Invalid Agent Skills metadata text")
    return value


def _mapping(node, limit):
    if not isinstance(node, MappingNode) or node.tag != MAP or len(node.value) > limit:
        raise SkillArchiveError("Invalid Agent Skills metadata mapping")
    out = {}
    for key, value in node.value:
        name = _string(key, 128)
        if name in out:
            raise SkillArchiveError("Duplicate Agent Skills metadata key")
        out[name] = value
    return out


def _frontmatter(raw):
    try:
        # Keep original file bytes in quarantine; only the explicitly shown
        # normalized body is mapped into a native advisory revision.
        text = raw.decode("utf-8", errors="strict")
        if "\x00" in text:
            raise SkillArchiveError("Invalid Skill instructions")
        lines = text.splitlines(keepends=True)
        if not lines or lines[0].rstrip("\r\n") != "---":
            raise SkillArchiveError("Missing Agent Skills frontmatter")
        end = next((i for i in range(1, min(len(lines), 257))
                    if lines[i].rstrip("\r\n") == "---"), None)
        if end is None:
            raise SkillArchiveError("Missing frontmatter terminator")
        header = "".join(lines[1:end])
        if len(header.encode("utf-8")) > MAX_HEADER:
            raise SkillArchiveError("Frontmatter byte limit")
        for i, token in enumerate(yaml.scan(header, Loader=yaml.SafeLoader)):
            if i >= 512 or isinstance(token, (AliasToken, AnchorToken, DirectiveToken, TagToken)):
                raise SkillArchiveError("Unsupported YAML token or metadata limit")
        nodes = _mapping(yaml.compose(header, Loader=yaml.SafeLoader), 6)
        if not {"name", "description"} <= nodes.keys() or nodes.keys() - FIELDS:
            raise SkillArchiveError("Unsupported Agent Skills frontmatter fields")
        limits = {"name": 64, "description": 1024, "license": 500,
                  "compatibility": 500, "allowed-tools": 2000}
        fields = {}
        for key, node in nodes.items():
            if key == "metadata":
                fields[key] = {k: _string(v, 500) for k, v in _mapping(node, 32).items()}
            else:
                fields[key] = _string(node, limits[key])
        _name(fields["name"])
        body = "".join(lines[end + 1:]).strip()
        if not body:
            raise SkillArchiveError("Missing Agent Skills instruction body")
        return fields, body
    except SkillArchiveError:
        raise
    except (UnicodeError, yaml.YAMLError, ValueError, TypeError, RecursionError) as exc:
        raise SkillArchiveError("Invalid Agent Skills frontmatter") from exc


def _read_archive(raw):
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_ARCHIVE:
        raise SkillArchiveError("Package archive limit")
    files, seen, casing, directories = {}, set(), {}, set()
    root = None
    total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if archive.comment or not 1 <= len(entries) <= MAX_FILES * 3:
                raise SkillArchiveError("Package entry or archive comment limit")
            for entry in entries:
                name = entry.filename
                is_dir = entry.is_dir()
                path = name[:-1] if is_dir else name
                parts = path.split("/")
                if name != entry.orig_filename or len(path) > 305 or any(not p for p in parts):
                    raise SkillArchiveError("Unsafe Agent Skills archive path")
                candidate = _name(parts[0])
                if root is None:
                    root = candidate
                if root != candidate or path.lower() in seen:
                    raise SkillArchiveError("Multiple roots or duplicate archive path")
                seen.add(path.lower())
                for i in range(1, len(parts) + 1):
                    prefix = "/".join(parts[:i])
                    prior = casing.setdefault(prefix.lower(), prefix)
                    if prior != prefix:
                        raise SkillArchiveError("Case-colliding archive path")
                relative = "/".join(parts[1:])
                file_type = stat.S_IFMT(entry.external_attr >> 16)
                if (entry.flag_bits & (1 | 0x40 | 0x2000) or entry.comment or entry.extra
                        or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                    raise SkillArchiveError("Unsupported archive member")
                if is_dir:
                    if file_type not in (0, stat.S_IFDIR) or entry.file_size != 0:
                        raise SkillArchiveError("Unsafe directory entry")
                    if relative:
                        _path(relative + "/placeholder")
                        directories.add(relative)
                    with archive.open(entry) as member:
                        if member.read(1):
                            raise SkillArchiveError("Nonempty directory")
                    continue
                if not relative or file_type not in (0, stat.S_IFREG) or entry.external_attr & 0x10:
                    raise SkillArchiveError("Unsupported file entry")
                if relative not in LICENSE_FILES:
                    _path(relative)
                if not 0 <= entry.file_size <= MAX_FILE or total + entry.file_size > MAX_TOTAL or len(files) >= MAX_FILES:
                    raise SkillArchiveError("Package content limit")
                with archive.open(entry) as member:
                    content = member.read(MAX_FILE + 1)
                if len(content) != entry.file_size or len(content) > MAX_FILE:
                    raise SkillArchiveError("Package content size mismatch")
                total += len(content)
                files[relative] = content
    except SkillArchiveError:
        raise
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, NotImplementedError, ValueError, zlib.error) as exc:
        raise SkillArchiveError("Invalid Agent Skills archive") from exc
    if root is None or SKILL not in files:
        raise SkillArchiveError("Missing named Skill directory or SKILL.md")
    for path in files.keys() | directories:
        parts = path.split("/")
        if any("/".join(parts[:i]) in files for i in range(1, len(parts))):
            raise SkillArchiveError("Package file and directory conflict")
    return root, files


def import_agent_skill(raw, *, expected_sha256=None):
    root, files = _read_archive(raw)
    fields, body = _frontmatter(files[SKILL])
    if fields["name"] != root:
        raise SkillArchiveError("Skill name must match directory")
    manifest = _canonical({
        "format": "agentic-company.agent-skills-quarantine.v1",
        "frontmatter": fields,
        "files": [{"path": path, "size": len(content), "sha256": _hash(content)}
                  for path, content in sorted(files.items())],
    })
    digest = _hash(manifest)
    if expected_sha256 is not None and digest != expected_sha256:
        raise SkillArchiveError("Unexpected package digest")
    meta = fields.get("metadata", {})
    return AgentSkillPackage(
        name=root, version=meta.get("agentic-company-version", meta.get("version", "not_declared")),
        license=fields.get("license", "not_declared"),
        provenance=meta.get("agentic-company-provenance", "Unverified Agent Skills archive"),
        content_sha256=digest, files=tuple(sorted(files.items())), frontmatter=fields, body=body,
    )


def export_agent_skill(*, name, version, license, provenance, description, instructions, native_sha256):
    """Export exactly one reviewed native revision, not executable capabilities."""
    _name(name)
    _metadata(name, version, license, provenance)
    # Quoted JSON strings are valid YAML string scalars; never interpolate
    # untrusted text as YAML syntax.
    q = lambda value: json.dumps(value, ensure_ascii=False)
    skill = ("---\nname: " + q(name) + "\ndescription: " + q(description)
             + "\nlicense: " + q(license) + "\nmetadata:\n"
             + "  agentic-company-version: " + q(version) + "\n"
             + "  agentic-company-provenance: " + q(provenance) + "\n"
             + "  agentic-company-native-sha256: " + q(native_sha256) + "\n---\n\n"
             + instructions + "\n").encode("utf-8")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        entry = zipfile.ZipInfo(name + "/" + SKILL, date_time=(1980, 1, 1, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = (stat.S_IFREG | 0o600) << 16
        archive.writestr(entry, skill)
    raw = stream.getvalue()
    package = import_agent_skill(raw)
    if package.body != instructions:
        raise SkillArchiveError("Native instruction body would change")
    return raw
