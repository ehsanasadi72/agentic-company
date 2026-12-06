#!/usr/bin/env python3
"""Generate a disposable, exact-origin Keycloak realm fixture. Does not deploy it."""
import argparse
import json
import os
from pathlib import Path
import stat
from urllib.parse import urlsplit


def https_url(value, *, origin_only=False):
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or
            parsed.query or parsed.fragment or (origin_only and parsed.path)):
        raise ValueError("Use exact HTTPS URLs without credentials, queries or fragments")
    return value


def private_secret(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("Use an owner-only regular client-secret file")
        secret = stream.read(1025).strip()
    if not 32 <= len(secret) <= 1024:
        raise ValueError("Provide a random disposable client secret of at least 32 characters")
    return secret


def realm_fixture(public_url, secret):
    browser = "agentic-company-browser"
    audience = "agentic-company-api"
    return {
        "realm": "agentic-company-fixture",
        "enabled": True,
        "sslRequired": "all",
        "registrationAllowed": False,
        "resetPasswordAllowed": False,
        "accessTokenLifespan": 300,
        "ssoSessionIdleTimeout": 600,
        "ssoSessionMaxLifespan": 1800,
        "clientScopes": [{
            "name": "profile", "protocol": "openid-connect",
        }, {
            "name": audience, "protocol": "openid-connect",
            "attributes": {"include.in.token.scope": "true"},
            "protocolMappers": [{
                "name": "exact-api-audience", "protocol": "openid-connect",
                "protocolMapper": "oidc-audience-mapper",
                "config": {"included.client.audience": audience,
                           "access.token.claim": "true", "id.token.claim": "false"},
            }, {
                "name": "authenticated-subject", "protocol": "openid-connect",
                "protocolMapper": "oidc-sub-mapper",
                "config": {"access.token.claim": "true"},
            }],
        }, {
            "name": "fixture-groups", "protocol": "openid-connect",
            "protocolMappers": [{
                "name": "groups-full-path", "protocol": "openid-connect",
                "protocolMapper": "oidc-group-membership-mapper",
                "config": {"full.path": "true", "claim.name": "groups",
                           "id.token.claim": "true", "access.token.claim": "true",
                           "userinfo.token.claim": "true"},
            }],
        }],
        "clients": [{
            "clientId": browser, "protocol": "openid-connect", "enabled": True,
            "publicClient": False, "secret": secret, "standardFlowEnabled": True,
            "directAccessGrantsEnabled": False, "serviceAccountsEnabled": False,
            "redirectUris": [public_url + "/api/auth/callback"], "webOrigins": [public_url],
            "attributes": {"pkce.code.challenge.method": "S256"},
            "defaultClientScopes": ["profile", "roles", "fixture-groups", audience],
        }, {
            "clientId": audience, "protocol": "openid-connect", "enabled": True,
            "publicClient": False, "standardFlowEnabled": False,
            "directAccessGrantsEnabled": False, "serviceAccountsEnabled": False,
        }],
        "groups": [{"name": "fixture", "subGroups": [
            {"name": "viewers"}, {"name": "editors"}, {"name": "reviewers"},
        ]}],
        "users": [{"username": name, "enabled": True, "emailVerified": False, "groups": groups}
                  for name, groups in [
                      ("fixture-bootstrap", []), ("fixture-viewer", ["/fixture/viewers"]),
                      ("fixture-editor", ["/fixture/editors"]),
                      ("fixture-reviewer", ["/fixture/reviewers"]),
                      ("fixture-outsider", []),
                  ]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-url", required=True)
    parser.add_argument("--secret-file", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path,
                        help="New realm JSON outside the repository")
    args = parser.parse_args()
    public_url = https_url(args.public_url, origin_only=True)
    fixture = realm_fixture(public_url, private_secret(args.secret_file))
    # No overwrite, no symlink following, no stdout secrets.
    descriptor = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(fixture, stream, indent=2)
        stream.write("\n")
    print("Disposable realm fixture written. Provision temporary user passwords separately.")


if __name__ == "__main__":
    main()
