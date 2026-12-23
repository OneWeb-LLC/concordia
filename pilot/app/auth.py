# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0
"""Simple email + password session auth for the pilot UI."""

from __future__ import annotations

import os
import secrets

from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse

SESSION_USER_KEY = "pilot_user"
SESSION_AUTH_KEY = "pilot_authenticated"


def auth_disabled() -> bool:
  return os.environ.get("CONCORDIA_PILOT_AUTH_DISABLED", "").lower() in (
      "1",
      "true",
      "yes",
  )


def login_configured() -> bool:
  return bool(
      os.environ.get("CONCORDIA_PILOT_LOGIN_EMAIL")
      and os.environ.get("CONCORDIA_PILOT_LOGIN_PASSWORD")
      and os.environ.get("CONCORDIA_PILOT_SESSION_SECRET")
  )


def session_secret() -> str:
  secret = os.environ.get("CONCORDIA_PILOT_SESSION_SECRET", "")
  if not secret and auth_disabled():
    return "dev-only-insecure-session-secret"
  if not secret:
    raise RuntimeError(
        "CONCORDIA_PILOT_SESSION_SECRET must be set for app login."
    )
  return secret


def verify_credentials(email: str, password: str) -> bool:
  expected_email = os.environ.get("CONCORDIA_PILOT_LOGIN_EMAIL", "").strip()
  expected_password = os.environ.get("CONCORDIA_PILOT_LOGIN_PASSWORD", "")
  if not expected_email or not expected_password:
    return False
  email_ok = secrets.compare_digest(
      email.strip().lower(), expected_email.lower()
  )
  password_ok = secrets.compare_digest(password, expected_password)
  return email_ok and password_ok


def is_authenticated(request: Request) -> bool:
  if auth_disabled():
    return True
  return bool(request.session.get(SESSION_AUTH_KEY))


def current_user(request: Request) -> str | None:
  if auth_disabled():
    return "dev"
  user = request.session.get(SESSION_USER_KEY)
  return user if isinstance(user, str) else None


def login_session(request: Request, email: str) -> None:
  request.session[SESSION_AUTH_KEY] = True
  request.session[SESSION_USER_KEY] = email.strip().lower()


def logout_session(request: Request) -> None:
  request.session.clear()


def require_user(request: Request) -> str:
  if auth_disabled():
    return "dev"
  if not login_configured():
    raise HTTPException(
        status_code=503,
        detail=(
            "Pilot login is not configured. Set CONCORDIA_PILOT_LOGIN_EMAIL, "
            "CONCORDIA_PILOT_LOGIN_PASSWORD, and CONCORDIA_PILOT_SESSION_SECRET."
        ),
    )
  if not is_authenticated(request):
    raise HTTPException(status_code=401, detail="Login required.")
  user = current_user(request)
  if not user:
    raise HTTPException(status_code=401, detail="Login required.")
  return user


def redirect_if_anonymous(request: Request, next_path: str = "/") -> RedirectResponse | None:
  if auth_disabled() or is_authenticated(request):
    return None
  return RedirectResponse(url=f"/login?next={next_path}", status_code=303)