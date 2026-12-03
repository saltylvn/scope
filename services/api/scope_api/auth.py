"""Check a Cognito access token and work out the caller's role.

Roles are Cognito groups: `owner`, `lead`, `member`. A person in several groups gets the
highest. A token with no Scope group has no access, even if it is otherwise valid.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import jwt

ROLE_ORDER = ("member", "lead", "owner")


class Unauthorized(Exception):  # noqa: N818
    """401: no token, or a token we cannot trust."""


class Forbidden(Exception):  # noqa: N818
    """403: a valid person without the role a route needs."""


@dataclass(frozen=True)
class Caller:
    sub: str
    username: str
    role: str

    def require(self, minimum: str) -> None:
        if ROLE_ORDER.index(self.role) < ROLE_ORDER.index(minimum):
            raise Forbidden(f"needs the {minimum} role")


KeyResolver = Callable[[str], Any]


class TokenVerifier:
    """Verifies RS256 access tokens issued by one user pool for one app client."""

    def __init__(self, region: str, user_pool_id: str, client_id: str, keys: KeyResolver | None):
        self.issuer = f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"
        self.client_id = client_id
        if keys is None:
            jwks = jwt.PyJWKClient(f"{self.issuer}/.well-known/jwks.json", cache_keys=True)

            def keys(token: str) -> Any:
                return jwks.get_signing_key_from_jwt(token).key

        self._keys = keys

    def verify(self, token: str | None) -> Caller:
        if not token:
            raise Unauthorized("missing token")
        try:
            claims = jwt.decode(
                token,
                self._keys(token),
                algorithms=["RS256"],
                issuer=self.issuer,
                options={"require": ["exp", "iat", "iss", "sub", "token_use", "client_id"]},
                leeway=30,
            )
        except Exception as exc:  # any decoding or key failure is a 401, never a 500
            raise Unauthorized("invalid token") from exc
        if claims.get("token_use") != "access":
            raise Unauthorized("not an access token")
        if claims.get("client_id") != self.client_id:
            raise Unauthorized("token is for another app")
        groups = [g for g in claims.get("cognito:groups", []) if g in ROLE_ORDER]
        if not groups:
            raise Forbidden("not a member of this Scope")
        role = max(groups, key=ROLE_ORDER.index)
        return Caller(sub=claims["sub"], username=claims.get("username", ""), role=role)
