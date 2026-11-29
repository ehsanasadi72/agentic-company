"""TLS/issuer/key and anonymous-access probes; never claims full OIDC acceptance."""

import argparse
from datetime import datetime, timezone
import json
import re

import jwt

from agentic_company.oidc import OIDCProvider, SecuritySettings

PENDING = ["browser_login_pkce_nonce", "browser_logout_and_expiry", "workspace_role_matrix",
           "membership_revocation", "real_token_audience_scope_expiry", "csrf_mutations",
           "provider_outage_and_rotation", "audit_attribution"]


def check_identity(settings, revision, *, transport=None):
    checks = []
    def add(name, ok):
        checks.append({"name": name, "status": "PASS" if ok else "FAIL"})
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Use the exact deployed source revision")
    report = {"format": 1, "checked_at": datetime.now(timezone.utc).isoformat(),
              "source_revision": revision, "status": "BLOCKED", "checks": checks,
              "full_identity_acceptance": False,
              "not_run": PENDING.copy()}
    try:
        settings.validate()
        if settings.mode != "oidc":
            raise ValueError("OIDC mode required")
        if settings.client_secret in {"REPLACE_ME", "NOT_CONFIGURED"}:
            raise ValueError("Real configuration required")
    except (ValueError, RuntimeError):
        add("configuration", False)
        return report
    add("configuration", True)
    provider = OIDCProvider(settings, transport=transport)
    try:
        try:
            metadata = provider.metadata()
            add("issuer_https_discovery", True)
            add("code_flow_advertised", "code" in metadata.get("response_types_supported", []))
            add("client_secret_basic_advertised", "client_secret_basic" in
                metadata.get("token_endpoint_auth_methods_supported", ["client_secret_basic"]))
            add("rs256_advertised", "RS256" in metadata.get("id_token_signing_alg_values_supported", []))
            usable = []
            for key in provider._keys:
                if key.get("kty") == "RSA" and key.get("use", "sig") == "sig" and key.get("alg", "RS256") == "RS256":
                    if isinstance(key.get("kid"), str) and key["kid"] and jwt.PyJWK.from_dict(key).key.key_size >= 2048:
                        usable.append(key["kid"])
            add("rsa_signing_key_2048", bool(usable) and all(sum(k.get("kid") == kid for k in provider._keys) == 1 for kid in usable))
        except Exception:
            # Provider/driver errors can embed sensitive response data or URLs.
            add("provider_metadata_or_keys", False)
        for name, path, expected, expected_body, headers in (
            ("api_health", "/api/health", 200, None, {}),
            ("anonymous_session", "/api/auth/session", 200, {"mode": "oidc", "authenticated": False}, {}),
            ("anonymous_workspace_denied", "/api/workspaces", 401, None, {}),
            ("invalid_bearer_denied", "/api/workspaces", 401, None, {"Authorization": "Bearer agentic-company-invalid-preflight"}),
        ):
            try:
                with provider.http.stream("GET", settings.public_url + path, headers=headers) as result:
                    ok = result.status_code == expected
                    if expected_body and ok:
                        raw = bytearray()
                        for part in result.iter_bytes():
                            raw.extend(part)
                            if len(raw) > 262144:
                                raise ValueError("Probe response too large")
                        response = json.loads(raw)
                        ok = isinstance(response, dict) and all(type(response.get(k)) is type(v) and response.get(k) == v for k, v in expected_body.items())
                add(name, ok)
            except Exception:
                add(name, False)
    finally:
        provider.http.close()
    report["status"] = "PRECHECKS_PASS" if all(row["status"] == "PASS" for row in checks) else "BLOCKED"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    try:
        report = check_identity(SecuritySettings.from_env(), args.revision)
    except (ValueError, RuntimeError):
        report = {"format": 1, "status": "BLOCKED", "full_identity_acceptance": False,
                  "checks": [{"name": "configuration", "status": "FAIL"}], "not_run": PENDING.copy()}
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PRECHECKS_PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
