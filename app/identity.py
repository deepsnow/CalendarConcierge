"""Who is viewing the app.

A published private or team app sits behind Grok Build sign-in. The hosting
gate adds a short-lived RS256 token to every request, and this module verifies
it against the issuer's published keys. On a local dev server, where no gate
exists, requests read as the simulated viewer in cursor/identity.dev.js.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

import httpx
import jwt

IDENTITY_HEADER = "x-cursor-identity-v2"
PERSON_HEADER = "x-cursor-identity"
DEFAULT_ISSUER = "https://api.cursor.com/apps/identity"
IDENTITY_VERSION = 2
LEEWAY_SECONDS = 60
REFETCH_COOLDOWN_SECONDS = 60

DEV_VIEWER_FILE = Path(__file__).resolve().parent.parent / "cursor" / "identity.dev.js"

_lock = threading.Lock()
_keys: dict[str, dict] = {}
_fetched_at: dict[str, float] = {}
_failed_at: dict[str, float] = {}


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _local_dev() -> bool:
    return _env("CURSOR_APP_ID") == "" and _env("VERCEL") == ""


def dev_viewer() -> dict:
    """The simulated local viewer, read from the generated dev file."""
    try:
        text = DEV_VIEWER_FILE.read_text()
    except OSError:
        return {"verified": False, "reason": "missing_header"}
    match = re.search(r"export const DEV_VIEWER\s*=\s*(\{.*?\})\s*;", text, re.S)
    if match is None:
        if re.search(r"export const DEV_VIEWER\s*=\s*null", text):
            return {"verified": False, "reason": "missing_header"}
        return {"verified": False, "reason": "dev_viewer_invalid"}
    # The generated file holds a flat object literal with string and number values.
    viewer: dict = {}
    for key, quoted, number in re.findall(r'(\w+)\s*:\s*(?:"([^"]*)"|(-?\d+))', match.group(1)):
        viewer[key] = quoted if number == "" else int(number)
    sub = viewer.get("sub")
    if not isinstance(sub, str) or sub == "":
        return {"verified": False, "reason": "dev_viewer_invalid"}
    user = re.fullmatch(r"user:(\d+)", sub)
    identity = {
        "verified": True,
        "simulated": True,
        "sub": sub,
        "kind": "person",
        "userId": int(user.group(1)) if user else 0,
        "email": viewer.get("email", ""),
        "name": viewer.get("name", ""),
        "stage": "production",
    }
    if "teamId" in viewer and viewer.get("teamRole") in ("admin", "member"):
        identity.update(appVisibility="team", teamId=viewer["teamId"], teamRole=viewer["teamRole"])
    else:
        identity["appVisibility"] = "private"
    return identity


def _fetch_keys(issuer: str) -> dict:
    response = httpx.get(issuer + "/keys", timeout=5)
    response.raise_for_status()
    keys = {}
    for jwk in response.json().get("keys", []):
        if jwk.get("kty") == "RSA" and isinstance(jwk.get("kid"), str):
            keys[jwk["kid"]] = jwt.PyJWK(jwk).key
    return keys


def _key_for(issuer: str, kid: str | None):
    with _lock:
        keys = _keys.get(issuer)
        now = time.time()
        if keys is None or (kid not in keys and now - _fetched_at.get(issuer, 0) > REFETCH_COOLDOWN_SECONDS):
            if keys is None and now - _failed_at.get(issuer, 0) < REFETCH_COOLDOWN_SECONDS:
                raise ConnectionError("issuer fetch failed recently")
            try:
                keys = _fetch_keys(issuer)
            except Exception as error:  # network or format failure
                _failed_at[issuer] = now
                raise ConnectionError("issuer unreachable") from error
            _keys[issuer] = keys
            _fetched_at[issuer] = now
        if kid is not None:
            return keys.get(kid)
        return next(iter(keys.values())) if len(keys) == 1 else None


def verify_token(token: str, source: str) -> dict:
    app_id = _env("CURSOR_APP_ID")
    if app_id == "":
        return {"verified": False, "reason": "app_id_unset"}
    issuer = (_env("CURSOR_APP_IDENTITY_ISSUER") or DEFAULT_ISSUER).rstrip("/")
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        return {"verified": False, "reason": "malformed_token"}
    if header.get("alg") != "RS256":
        return {"verified": False, "reason": "malformed_token"}
    try:
        key = _key_for(issuer, header.get("kid"))
    except ConnectionError:
        return {"verified": False, "reason": "issuer_unreachable"}
    if key is None:
        return {"verified": False, "reason": "unknown_key"}
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=app_id,
            issuer=issuer,
            leeway=LEEWAY_SECONDS,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        return {"verified": False, "reason": "expired"}
    except jwt.InvalidAudienceError:
        return {"verified": False, "reason": "wrong_audience"}
    except jwt.InvalidIssuerError:
        return {"verified": False, "reason": "wrong_issuer"}
    except jwt.PyJWTError:
        return {"verified": False, "reason": "bad_signature"}
    return _identity_from_claims(claims, source)


def _identity_from_claims(claims: dict, source: str) -> dict:
    invalid = {"verified": False, "reason": "invalid_claims"}
    sub, email, name, idp = claims.get("sub"), claims.get("email"), claims.get("name"), claims.get("idp")
    if not (
        isinstance(sub, str)
        and isinstance(email, str)
        and isinstance(claims.get("email_verified"), bool)
        and isinstance(name, str)
        and isinstance(idp, dict)
        and idp.get("provider") == "cursor"
        and isinstance(idp.get("sub"), str)
    ):
        return invalid
    base = {
        "verified": True,
        "simulated": False,
        "sub": sub,
        "email": email,
        "name": name,
        "stage": "preview" if claims.get("stage") == "preview" else "production",
    }
    person_format = source == "person" or (
        source == "forwarded" and "ver" not in claims and "kind" not in claims
    )
    if person_format:
        if claims.get("kind", "person") != "person":
            return invalid
    elif claims.get("ver") != IDENTITY_VERSION:
        return invalid
    elif claims.get("kind") == "key":
        return _key_identity(base, claims)
    elif claims.get("kind") != "person":
        return invalid
    user = re.fullmatch(r"user:(\d+)", sub)
    if user is None:
        return invalid
    person = {**base, "kind": "person", "userId": int(user.group(1))}
    visibility = claims.get("app_visibility")
    if visibility == "private":
        return {**person, "appVisibility": "private"}
    if (
        visibility == "team"
        and isinstance(claims.get("team_id"), (int, float))
        and claims.get("team_role") in ("admin", "member")
    ):
        return {**person, "appVisibility": "team", "teamId": claims["team_id"], "teamRole": claims["team_role"]}
    return invalid


def _key_identity(base: dict, claims: dict) -> dict:
    invalid = {"verified": False, "reason": "invalid_claims"}
    owner_user, owner_team = claims.get("owner_user_id"), claims.get("owner_team_id")
    if base["email"] != "" or claims.get("email_verified") is not False:
        return invalid
    if isinstance(owner_user, (int, float)) and owner_team is None:
        owner = {"ownerUserId": owner_user}
    elif isinstance(owner_team, (int, float)) and owner_user is None:
        owner = {"ownerTeamId": owner_team}
    else:
        return invalid
    key = {**base, "email": "", "kind": "key", **owner}
    visibility = claims.get("app_visibility")
    if visibility == "team" and claims.get("team_role") == "service" and isinstance(claims.get("team_id"), (int, float)):
        return {**key, "appVisibility": "team", "teamId": claims["team_id"], "teamRole": "service"}
    if visibility in ("private", "public") and "team_id" not in claims and "team_role" not in claims:
        return {**key, "appVisibility": visibility}
    return invalid


def get_identity(headers) -> dict:
    token = headers.get(IDENTITY_HEADER)
    if token:
        return verify_token(token, "v2")
    person = headers.get(PERSON_HEADER)
    if not person:
        return dev_viewer() if _local_dev() else {"verified": False, "reason": "missing_header"}
    return verify_token(person, "person")
