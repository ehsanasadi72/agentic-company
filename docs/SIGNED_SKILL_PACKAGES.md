# Private signed Skill packages

The native quarantine flow remains offline-first and does not require an external registry. This extension adds optional Ed25519 signatures for native and Agent Skills ZIP formats. The signer is the SHA-256 digest of the 32-byte raw public key. The signature binds the Workspace UUID, package format, exact archive SHA-256, exact manifest SHA-256 and signer key ID. The private key stays with the publisher.

Set `AGENTIC_COMPANY_SKILL_TRUST_PATH` in the selected private deployment environment to an absolute, owner-only regular JSON file readable by the API UID. The optional Compose overlay mounts it read-only; alternatively configure `AGENTIC_COMPANY_SKILL_TRUST_FILE` for the API process. No trust key is accepted from a package itself. The file has this schema (illustrative values, not real keys):

```json
{
  "schema_version": 1,
  "workspaces": {
    "<workspace-uuid>": {
      "require_signed": true,
      "keys": {
        "<sha256-of-raw-ed25519-public-key>": "<canonical-base64-32-byte-public-key>"
      }
    }
  }
}
```

Sign a bounded archive offline with `python3 scripts/sign_skill_package.py sign --archive /private/package.zip --format native --workspace-id <workspace-uuid> --key /private/signer.pem`. Keep private output and the signature receipt. Verification uses the same arguments with `verify`, a trusted public PEM and `--signature-file /private/signature.json`. Send the signature and signer ID as `X-Skill-Detached-Signature` and `X-Skill-Signer-Key-Id` on the existing exact quarantine upload. Review still requires the existing independent reviewer and exact revision checks.

Absent a policy, unsigned packages keep the prior compatibility behavior. Explicit required-signature policy rejects unsigned uploads, preview and import. A signed package always requires its current trusted signer. Remove a signer from the reviewed private policy to block new quarantine/review/import for that key. Inspect shows whether current policy is satisfied; historical content and receipt remain available through existing authorization. Signature verification grants neither activation nor tool access; existing activated revisions are not retroactively disabled by this policy. Rotate by reviewing the new public key, provision it alongside the old, verify current policy, then retire the old trust entry. No publisher private keys belong in the repository or API.

Migration `0137_signed_skill_packages` preserves legacy rows with null signature fields. Downgrade refuses signed records. OCI distribution is deferred: it would add an external transport/trust surface, not a native execution prerequisite. No OCI adapter, live signature rehearsal or acceptance is claimed.
