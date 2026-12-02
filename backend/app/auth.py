"""Optional Firebase ID-token authentication.

The frontend attaches `Authorization: Bearer <firebase-id-token>`. When
REQUIRE_AUTH is false (default for local development) the token is ignored and
requests are allowed. When true, the token is verified against Google's public
keys for the configured Firebase project, with no service-account file needed.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings

logger = logging.getLogger(__name__)
_bearer = HTTPBearer(auto_error=False)


@dataclass
class User:
    uid: str
    email: Optional[str] = None
    anonymous: bool = False


def _verify_firebase_token(token: str, project_id: str) -> User:
    from google.auth.transport import requests as g_requests
    from google.oauth2 import id_token as g_id_token

    try:
        claims = g_id_token.verify_firebase_token(
            token, g_requests.Request(), audience=project_id
        )
    except Exception as exc:
        logger.info("Firebase token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc
    if not claims:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    return User(uid=claims.get("user_id") or claims.get("sub", ""),
                email=claims.get("email"))


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> User:
    if not settings.require_auth:
        return User(uid="anonymous", anonymous=True)

    if not settings.firebase_project_id:
        logger.error("REQUIRE_AUTH is on but FIREBASE_PROJECT_ID is not set.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server authentication is misconfigured.",
        )
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _verify_firebase_token(credentials.credentials, settings.firebase_project_id)
