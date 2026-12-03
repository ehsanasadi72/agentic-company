"""Pinned-issuer OIDC authorization-code flow and RS256 token verification."""

from dataclasses import dataclass, field
import os
import threading
import time
from urllib.parse import urlsplit

import httpx
import jwt

from agentic_company.secrets import read_secret


def origin(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("OIDC and public URLs must use HTTPS without credentials")
    if parts.query or parts.fragment:
        raise ValueError("Configured URLs cannot contain a query or fragment")
    return f"{parts.scheme}://{parts.netloc}"


@dataclass(frozen=True)
class SecuritySettings:
    mode: str = "local"
    issuer: str = ""
    client_id: str = ""
    audience: str = ""
    public_url: str = ""
    client_secret: str = field(default="", repr=False)
    admin_subjects: frozenset[str] = frozenset()
    api_scope: str = "agentic-company-api"
    session_seconds: int = 3600
    service_audience: str = ""
    backchannel_logout: bool = False

    def validate(self) -> None:
        if self.mode not in {"local", "oidc"}:
            raise RuntimeError("AGENTIC_COMPANY_SECURITY_MODE must be local or oidc")
        if self.mode == "local":
            return
        if not all((self.issuer, self.client_id, self.audience, self.public_url,
                    self.client_secret, self.admin_subjects, self.api_scope)):
            raise RuntimeError("OIDC mode requires issuer, client, audience, public URL, private secret and admin subjects")
        try:
            origin(self.issuer)
            if origin(self.public_url) != self.public_url:
                raise ValueError("Public URL must be an origin without a path")
        except ValueError as exc:
            raise RuntimeError(str(exc)) from None
        if self.service_audience and (self.service_audience in {self.client_id, self.audience} or
                len(self.service_audience) > 255 or self.service_audience != self.service_audience.strip()):
            raise RuntimeError("Service audience must be distinct from the browser and human API")
        if self.client_id == self.audience:
            raise RuntimeError("OIDC browser client ID and API audience must differ")
        if not 300 <= self.session_seconds <= 28800:
            raise RuntimeError("Session lifetime must be between 300 and 28800 seconds")

    @classmethod
    def from_env(cls) -> "SecuritySettings":
        mode = os.getenv("AGENTIC_COMPANY_SECURITY_MODE", "local")
        if mode != "local" and not os.getenv("AGENTIC_COMPANY_OIDC_CLIENT_SECRET_FILE"):
            raise RuntimeError("OIDC client secret must use AGENTIC_COMPANY_OIDC_CLIENT_SECRET_FILE")
        settings = cls(
            mode=mode,
            issuer=os.getenv("AGENTIC_COMPANY_OIDC_ISSUER", ""),
            client_id=os.getenv("AGENTIC_COMPANY_OIDC_CLIENT_ID", ""),
            audience=os.getenv("AGENTIC_COMPANY_OIDC_AUDIENCE", ""),
            public_url=os.getenv("AGENTIC_COMPANY_PUBLIC_URL", ""),
            client_secret=read_secret("AGENTIC_COMPANY_OIDC_CLIENT_SECRET") or "",
            admin_subjects=frozenset(x.strip() for x in os.getenv("AGENTIC_COMPANY_OIDC_ADMIN_SUBJECTS", "").split(",") if x.strip()),
            api_scope=os.getenv("AGENTIC_COMPANY_OIDC_API_SCOPE", "agentic-company-api"),
            service_audience=os.getenv("AGENTIC_COMPANY_OIDC_SERVICE_AUDIENCE", ""),
            backchannel_logout=os.getenv("AGENTIC_COMPANY_OIDC_BACKCHANNEL_LOGOUT", "false") == "true",
        )
        settings.validate()
        return settings


class OIDCUnavailable(Exception):
    pass


class InvalidIdentity(Exception):
    pass


def _bounded_identity_text(value) -> bool:
    if not isinstance(value, str) or not 1 <= len(value) <= 255 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        return False
    try:
        value.encode("utf-8")
    except UnicodeError:
        return False
    return True


class OIDCProvider:
    def __init__(self, settings: SecuritySettings, transport=None):
        self.settings = settings
        self.http = httpx.Client(timeout=10, follow_redirects=False, transport=transport, trust_env=False)
        self._lock = threading.Lock()
        self._discovery: dict = {}
        self._keys: list[dict] = []
        self._expires = 0.0
        self._refreshed = 0.0

    def _json(self, method: str, url: str, **kwargs) -> dict:
        try:
            with self.http.stream(method, url, **kwargs) as response:
                response.raise_for_status()
                raw = bytearray()
                for part in response.iter_bytes():
                    raw.extend(part)
                    if len(raw) > 262144:
                        raise ValueError("OIDC response too large")
                import json
                result = json.loads(raw)
                if not isinstance(result, dict):
                    raise ValueError("Invalid OIDC response")
                return result
        except (httpx.HTTPError, ValueError):
            raise OIDCUnavailable("Identity provider unavailable") from None

    def metadata(self, *, refresh=False) -> dict:
        with self._lock:
            now = time.monotonic()
            if self._discovery and now < self._expires and (not refresh or now - self._refreshed < 30):
                return self._discovery
            data = self._json("GET", self.settings.issuer.rstrip("/") + "/.well-known/openid-configuration")
            try:
                if data.get("issuer") != self.settings.issuer:
                    raise ValueError("Issuer mismatch")
                for key in ("jwks_uri", "authorization_endpoint", "token_endpoint"):
                    if origin(data[key]) != origin(self.settings.issuer):
                        raise ValueError("Cross-origin identity endpoint")
                if "S256" not in data.get("code_challenge_methods_supported", []):
                    raise ValueError("Provider must support S256 PKCE")
                keys = self._json("GET", data["jwks_uri"]).get("keys")
                if not isinstance(keys, list) or not keys or len(keys) > 100:
                    raise ValueError("Invalid signing keys")
            except (ValueError, KeyError, TypeError):
                raise OIDCUnavailable("Invalid identity provider configuration") from None
            self._discovery, self._keys = data, keys
            self._expires, self._refreshed = now + 300, now
            return data

    def _signing_key(self, token: str):
        if not isinstance(token, str) or not token or len(token) > 16384:
            raise InvalidIdentity()
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise InvalidIdentity()
        self.metadata()
        candidates = [key for key in self._keys if key.get("kid") == header["kid"]]
        if not candidates:
            self.metadata(refresh=True)
            candidates = [key for key in self._keys if key.get("kid") == header["kid"]]
        if len(candidates) != 1:
            raise InvalidIdentity()
        key = candidates[0]
        if key.get("kty") != "RSA" or key.get("use", "sig") != "sig" or key.get("alg", "RS256") != "RS256":
            raise InvalidIdentity()
        public_key = jwt.PyJWK.from_dict(key, algorithm="RS256").key
        if public_key.key_size < 2048:
            raise InvalidIdentity()
        return public_key

    def verify(self, token: str, *, audience: str, nonce: str | None = None,
               required_scope: str | None = None) -> dict:
        try:
            claims = jwt.decode(token, self._signing_key(token),
                                algorithms=["RS256"], issuer=self.settings.issuer,
                                audience=audience, leeway=5,
                                options={"require": ["iss", "sub", "aud", "exp", "iat"]})
            if "events" in claims or not isinstance(claims["sub"], str) or not 1 <= len(claims["sub"]) <= 255:
                raise InvalidIdentity()
            if nonce is not None:
                if claims.get("nonce") != nonce:
                    raise InvalidIdentity()
                if claims.get("azp", self.settings.client_id) != self.settings.client_id:
                    raise InvalidIdentity()
                if isinstance(claims["aud"], list) and len(claims["aud"]) > 1 and not claims.get("azp"):
                    raise InvalidIdentity()
            elif (not isinstance(claims.get("scope"), str) or
                  (required_scope or self.settings.api_scope) not in claims["scope"].split()):
                raise InvalidIdentity()
            return claims
        except (jwt.PyJWTError, ValueError, KeyError, TypeError):
            raise InvalidIdentity() from None

    def verify_logout(self, token: str, *, now: int | None = None) -> dict:
        """A logout token is neither an ID token nor a human/service API token."""
        if not self.settings.backchannel_logout:
            raise InvalidIdentity()
        now = int(time.time()) if now is None else now
        try:
            claims = jwt.decode(token, self._signing_key(token), algorithms=["RS256"],
                issuer=self.settings.issuer, audience=self.settings.client_id, leeway=5,
                options={"require": ["iss", "aud", "iat", "jti", "events"]})
            if (claims["aud"] not in (self.settings.client_id, [self.settings.client_id])
                    or claims.get("azp", self.settings.client_id) != self.settings.client_id
                    or "nonce" in claims or "scope" in claims
                    or claims["events"] != {"http://schemas.openid.net/event/backchannel-logout": {}}
                    or type(claims["iat"]) is not int or not now - 300 <= claims["iat"] <= now + 5
                    or not _bounded_identity_text(claims["jti"])
                    or not ("sid" in claims or "sub" in claims)
                    or any(key in claims and not _bounded_identity_text(claims[key]) for key in ("sid", "sub"))):
                raise InvalidIdentity()
            return claims
        except (jwt.PyJWTError, ValueError, KeyError, TypeError, UnicodeError):
            raise InvalidIdentity() from None

    def exchange(self, code: str, verifier: str) -> dict:
        return self._json("POST", self.metadata()["token_endpoint"], data={
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": self.settings.public_url + "/api/auth/callback",
            "client_id": self.settings.client_id, "code_verifier": verifier,
        }, auth=(self.settings.client_id, self.settings.client_secret))
