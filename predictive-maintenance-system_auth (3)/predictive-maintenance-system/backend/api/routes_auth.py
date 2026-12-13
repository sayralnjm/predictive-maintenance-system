"""
Authentication and profile endpoints.

    POST /api/auth/login            check credentials, set the session cookie
    GET  /api/auth/me               the signed-in user's profile
    PUT  /api/auth/profile          update full name, role, e-mail, department
    POST /api/auth/change-password  verify current password, store the new hash
    POST /api/auth/logout           close the session and clear the cookie

The session token travels in an HttpOnly, SameSite=Strict cookie, so page
scripts cannot read it and other sites cannot send it. `require_user` is the
dependency that main.py attaches to every other /api router.

Owner: Member 3 — Backend API & Integration Developer
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend import config
from backend.api.schemas import (ChangePasswordRequest, LoginRequest, LoginResponse, ProfileUpdateRequest,
                                 StatusResponse, UserProfile)
from backend.services import auth_service
from backend.services.auth_service import AuthError

router = APIRouter(prefix="/api/auth", tags=["Authentication & Profile"])


def _token(request: Request) -> str | None:
    return request.cookies.get(config.SESSION_COOKIE)


def _http(err: AuthError) -> HTTPException:
    return HTTPException(status_code=err.status, detail=err.detail())


def require_user(request: Request) -> dict[str, Any] | None:
    """Dependency: the signed-in user, or HTTP 401. Public paths pass through."""
    if request.url.path in config.AUTH_PUBLIC_PATHS:
        return None
    user = auth_service.session_user(_token(request))
    if user is None:
        raise HTTPException(status_code=401, detail={"code": "not_authenticated",
                                                     "message": "Please sign in to continue."})
    request.state.user = user
    return user


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        config.SESSION_COOKIE, token,
        max_age=config.SESSION_TTL_HOURS * 3600,
        httponly=True, samesite="strict", secure=config.COOKIE_SECURE, path="/",
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response):
    try:
        user, token, expires_at = auth_service.login(payload.username, payload.password)
    except AuthError as err:
        raise _http(err) from None
    _set_cookie(response, token)
    return {"user": user, "expires_at": expires_at}


@router.get("/me", response_model=UserProfile)
def me(user: dict = Depends(require_user)):
    return user


@router.put("/profile", response_model=UserProfile)
def update_profile(payload: ProfileUpdateRequest, user: dict = Depends(require_user)):
    return auth_service.update_profile(user, payload.model_dump())


@router.post("/change-password", response_model=StatusResponse)
def change_password(payload: ChangePasswordRequest, request: Request, user: dict = Depends(require_user)):
    try:
        auth_service.change_password(user, _token(request), payload.current_password, payload.new_password)
    except AuthError as err:
        raise _http(err) from None
    return {"message": "Password changed."}


@router.post("/logout", response_model=StatusResponse)
def logout(request: Request, response: Response):
    auth_service.logout(_token(request))
    response.delete_cookie(config.SESSION_COOKIE, path="/", httponly=True, samesite="strict",
                           secure=config.COOKIE_SECURE)
    return {"message": "Signed out."}
