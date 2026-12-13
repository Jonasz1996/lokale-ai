"""Local login with TOTP, user management, and optional OIDC that links to existing accounts."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from .context import SESSION_COOKIE, Context, User, ctx, current_user, optional_user, require_admin
from .security import hash_password, new_totp_secret, totp_uri, verify_password, verify_totp

router = APIRouter(prefix="/api/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/users", tags=["users"])

_FAILS: dict[str, list[float]] = {}
_MAX_FAILS, _FAIL_WINDOW = 8, 300
_DUMMY_HASH = hash_password("not-a-real-password")


def _rate_limited(key: str) -> bool:
    now = time.time()
    fails = [t for t in _FAILS.get(key, []) if now - t < _FAIL_WINDOW]
    _FAILS[key] = fails
    return len(fails) >= _MAX_FAILS


def _fail(key: str) -> None:
    _FAILS.setdefault(key, []).append(time.time())


def bootstrap_admin(c: Context) -> None:
    s = c.settings
    if s.admin_user and s.admin_password and not c.db.one("SELECT 1 FROM users LIMIT 1"):
        c.db.execute(
            "INSERT INTO users(username,pw_hash,role,created) VALUES(?,?,?,?)",
            (s.admin_user, hash_password(s.admin_password), "admin", time.time()),
        )
        c.db.audit("system", "bootstrap_admin", {"username": s.admin_user})


def _new_session(c: Context, response: Response, user_id: int, mfa_ok: bool) -> None:
    token = secrets.token_urlsafe(32)
    expires = time.time() + c.settings.session_hours * 3600
    c.db.execute("INSERT INTO sessions(token,user_id,expires,mfa_ok) VALUES(?,?,?,?)", (token, user_id, expires, int(mfa_ok)))
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=c.settings.session_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=c.settings.secure_cookies,
        path="/",
    )


class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)


class SetupIn(LoginIn):
    pass


class CodeIn(BaseModel):
    code: str = Field(max_length=12)


@router.get("/status")
def status(request: Request, c: Context = Depends(ctx)):
    user = optional_user(request)
    return {
        "needs_setup": c.db.one("SELECT 1 FROM users LIMIT 1") is None,
        "oidc": {"enabled": c.settings.oidc_enabled, "label": c.settings.oidc_label},
        "user": user.public() if user and (user.mfa_ok or not user.totp_enabled) else None,
        "mfa_pending": bool(user and user.totp_enabled and not user.mfa_ok),
    }


@router.post("/setup")
def setup(body: SetupIn, response: Response, c: Context = Depends(ctx)):
    """First-run: create the first admin. Only works while there are no users."""
    if c.db.one("SELECT 1 FROM users LIMIT 1"):
        raise HTTPException(409, "already_set_up")
    if len(body.password) < 10:
        raise HTTPException(400, "password_too_short")
    cur = c.db.execute(
        "INSERT INTO users(username,pw_hash,role,created) VALUES(?,?,?,?)",
        (body.username.strip(), hash_password(body.password), "admin", time.time()),
    )
    c.db.audit(body.username, "setup_admin")
    _new_session(c, response, cur.lastrowid, mfa_ok=True)
    return {"ok": True}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, c: Context = Depends(ctx)):
    key = f"{request.client.host if request.client else '?'}:{body.username.lower()}"
    if _rate_limited(key):
        raise HTTPException(429, "too_many_attempts")
    row = c.db.one("SELECT id,pw_hash,totp_enabled FROM users WHERE username=?", (body.username.strip(),))
    if row is None:
        verify_password(body.password, _DUMMY_HASH)  # same timing for unknown users
    if row is None or not verify_password(body.password, row["pw_hash"]):
        _fail(key)
        c.db.audit(body.username, "login_failed")
        raise HTTPException(401, "invalid_credentials")
    _new_session(c, response, row["id"], mfa_ok=not row["totp_enabled"])
    c.db.audit(body.username, "login")
    return {"mfa_required": bool(row["totp_enabled"])}


@router.post("/mfa")
def mfa(body: CodeIn, request: Request, c: Context = Depends(ctx)):
    user = optional_user(request)
    if user is None:
        raise HTTPException(401, "login_required")
    key = f"mfa:{user.id}"
    if _rate_limited(key):
        raise HTTPException(429, "too_many_attempts")
    row = c.db.one("SELECT totp_secret FROM users WHERE id=?", (user.id,))
    if not row or not row["totp_secret"] or not verify_totp(row["totp_secret"], body.code):
        _fail(key)
        raise HTTPException(401, "invalid_code")
    c.db.execute("UPDATE sessions SET mfa_ok=1 WHERE token=?", (request.cookies.get(SESSION_COOKIE),))
    return {"ok": True}


@router.post("/logout")
def logout(request: Request, response: Response, c: Context = Depends(ctx)):
    c.db.execute("DELETE FROM sessions WHERE token=?", (request.cookies.get(SESSION_COOKIE),))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.post("/totp/begin")
def totp_begin(user: User = Depends(current_user), c: Context = Depends(ctx)):
    secret = new_totp_secret()
    c.state.setdefault("totp_pending", {})[user.id] = (secret, time.time())
    return {"secret": secret, "uri": totp_uri(secret, user.username)}


@router.post("/totp/confirm")
def totp_confirm(body: CodeIn, request: Request, user: User = Depends(current_user), c: Context = Depends(ctx)):
    pending = c.state.get("totp_pending", {}).pop(user.id, None)
    if not pending or time.time() - pending[1] > 600 or not verify_totp(pending[0], body.code):
        raise HTTPException(400, "invalid_code")
    c.db.execute("UPDATE users SET totp_secret=?, totp_enabled=1 WHERE id=?", (pending[0], user.id))
    c.db.execute("UPDATE sessions SET mfa_ok=1 WHERE token=?", (request.cookies.get(SESSION_COOKIE),))
    c.db.audit(user.username, "totp_enabled")
    return {"ok": True}


class PasswordIn(BaseModel):
    current: str = Field(max_length=256)
    new: str = Field(min_length=10, max_length=256)


@router.post("/password")
def change_password(body: PasswordIn, user: User = Depends(current_user), c: Context = Depends(ctx)):
    row = c.db.one("SELECT pw_hash FROM users WHERE id=?", (user.id,))
    if not verify_password(body.current, row["pw_hash"]):
        raise HTTPException(400, "invalid_credentials")
    c.db.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_password(body.new), user.id))
    c.db.audit(user.username, "password_changed")
    return {"ok": True}


# ---------------------------------------------------------------- OIDC ----
async def _oidc_meta(c: Context) -> dict:
    meta = c.state.get("oidc_meta")
    if meta and time.time() - meta["_at"] < 3600:
        return meta
    url = c.settings.oidc_issuer.rstrip("/") + "/.well-known/openid-configuration"
    r = await c.http.get(url, timeout=10)
    r.raise_for_status()
    meta = r.json()
    meta["_at"] = time.time()
    c.state["oidc_meta"] = meta
    return meta


def _redirect_uri(request: Request, c: Context) -> str:
    base = c.settings.public_url.rstrip("/") or str(request.base_url).rstrip("/")
    return base + "/api/auth/oidc/callback"


@router.get("/oidc/start")
async def oidc_start(request: Request, link: int = 0, c: Context = Depends(ctx)):
    if not c.settings.oidc_enabled:
        raise HTTPException(404, "oidc_disabled")
    link_user = None
    if link:
        link_user = current_user(request)
    meta = await _oidc_meta(c)
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    pend = c.state.setdefault("oidc_pending", {})
    for k in [k for k, v in pend.items() if time.time() - v["at"] > 600]:
        pend.pop(k, None)
    pend[state] = {"verifier": verifier, "at": time.time(), "link_user": link_user.id if link_user else None}
    params = {
        "response_type": "code",
        "client_id": c.settings.oidc_client_id,
        "redirect_uri": _redirect_uri(request, c),
        "scope": "openid profile email",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return RedirectResponse(meta["authorization_endpoint"] + "?" + urlencode(params))


@router.get("/oidc/callback")
async def oidc_callback(request: Request, code: str = "", state: str = "", c: Context = Depends(ctx)):
    pend = c.state.get("oidc_pending", {}).pop(state, None)
    if not pend or not code:
        return RedirectResponse("/#/login?error=oidc_state")
    meta = await _oidc_meta(c)
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": _redirect_uri(request, c),
        "client_id": c.settings.oidc_client_id,
        "code_verifier": pend["verifier"],
    }
    if c.settings.oidc_client_secret:  # confidential client; public clients rely on PKCE alone
        form["client_secret"] = c.settings.oidc_client_secret
    tok = await c.http.post(meta["token_endpoint"], data=form, timeout=10)
    if tok.status_code != 200:
        return RedirectResponse("/#/login?error=oidc_token")
    info = await c.http.get(
        meta["userinfo_endpoint"], headers={"Authorization": f"Bearer {tok.json().get('access_token', '')}"}, timeout=10
    )
    sub = info.json().get("sub") if info.status_code == 200 else None
    if not sub:
        return RedirectResponse("/#/login?error=oidc_userinfo")
    if pend["link_user"]:
        # Explicit link from a logged-in local account. Never creates accounts.
        c.db.execute("UPDATE users SET oidc_sub=? WHERE id=?", (sub, pend["link_user"]))
        c.db.audit(None, "oidc_linked", {"user_id": pend["link_user"]})
        return RedirectResponse("/#/account?linked=1")
    row = c.db.one("SELECT id,username FROM users WHERE oidc_sub=?", (sub,))
    if row is None:
        return RedirectResponse("/#/login?error=oidc_not_linked")
    resp = RedirectResponse("/#/")
    _new_session(c, resp, row["id"], mfa_ok=True)
    c.db.audit(row["username"], "login_oidc")
    return resp


@router.post("/oidc/unlink")
def oidc_unlink(user: User = Depends(current_user), c: Context = Depends(ctx)):
    c.db.execute("UPDATE users SET oidc_sub=NULL WHERE id=?", (user.id,))
    c.db.audit(user.username, "oidc_unlinked")
    return {"ok": True}


# --------------------------------------------------------------- users ----
class NewUserIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=10, max_length=256)
    role: str = Field(pattern="^(admin|viewer)$")


@users_router.get("")
def list_users(_: User = Depends(require_admin), c: Context = Depends(ctx)):
    rows = c.db.all("SELECT id,username,role,totp_enabled,oidc_sub IS NOT NULL AS linked FROM users ORDER BY id")
    return [dict(r) for r in rows]


@users_router.post("")
def add_user(body: NewUserIn, admin: User = Depends(require_admin), c: Context = Depends(ctx)):
    if c.db.one("SELECT 1 FROM users WHERE username=?", (body.username,)):
        raise HTTPException(409, "user_exists")
    c.db.execute(
        "INSERT INTO users(username,pw_hash,role,created) VALUES(?,?,?,?)",
        (body.username, hash_password(body.password), body.role, time.time()),
    )
    c.db.audit(admin.username, "user_added", {"username": body.username, "role": body.role})
    return {"ok": True}


@users_router.delete("/{user_id}")
def delete_user(user_id: int, admin: User = Depends(require_admin), c: Context = Depends(ctx)):
    if user_id == admin.id:
        raise HTTPException(400, "cannot_delete_self")
    c.db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    c.db.execute("DELETE FROM users WHERE id=?", (user_id,))
    c.db.audit(admin.username, "user_deleted", {"id": user_id})
    return {"ok": True}
