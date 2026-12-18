"""Application factory and core routes (plugins admin, about & updates, audit)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import time
from pathlib import Path

import httpx
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .auth import bootstrap_admin, users_router
from .auth import router as auth_router
from .config import Settings
from .context import Context, User, ctx, current_user, require_admin
from .db import DB
from .plugins import PLUGIN_ID, PluginRegistry, install_zip
from .plugins.usage import build_proxy

log = logging.getLogger("lokaleai")
STATIC = Path(__file__).parent / "static"
SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)")


def _semver(v: str) -> tuple[int, int, int] | None:
    m = SEMVER.match(v or "")
    return tuple(int(x) for x in m.groups()) if m else None  # type: ignore[return-value]


class EnableIn(BaseModel):
    enabled: bool


def create_app(settings: Settings | None = None, start_background: bool = True) -> FastAPI:
    settings = settings or Settings()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        c: Context = app.state.ctx
        proxy_server = None
        if start_background:
            c.plugins.start()
            c.state["prune"] = asyncio.create_task(_prune_loop(c))
            if settings.proxy_enabled:
                proxy_app = build_proxy(c, c.plugins.plugins["usage"])
                cfg = uvicorn.Config(proxy_app, host=settings.host, port=settings.proxy_port, log_level="warning")
                proxy_server = uvicorn.Server(cfg)
                c.state["proxy"] = asyncio.create_task(proxy_server.serve())
        yield
        if proxy_server:
            proxy_server.should_exit = True
        await c.plugins.stop()
        if "prune" in c.state:
            c.state["prune"].cancel()
        await c.http.aclose()

    app = FastAPI(title="Lokale AI", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None)
    c = Context(settings=settings, db=DB(settings.db_path), http=httpx.AsyncClient())
    c.plugins = PluginRegistry(c)
    app.state.ctx = c
    bootstrap_admin(c)

    CSP = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    PERMISSIONS_POLICY = (
        "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), "
        "payment=(), usb=(), interest-cohort=()"
    )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # CSRF: state-changing API calls must carry our custom header (not settable cross-site without CORS).
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.url.path.startswith("/api/")
            and request.headers.get("x-lai") != "1"
        ):
            return JSONResponse({"detail": "csrf"}, status_code=403)
        resp: Response = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        resp.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        resp.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        resp.headers.setdefault("Content-Security-Policy", CSP)
        if c.settings.hsts:
            # Off by default: a reverse proxy (NPM) usually sets HSTS, and a duplicate header fails scanners.
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    app.include_router(auth_router)
    app.include_router(users_router)
    c.plugins.mount(app)

    # ------------------------------------------------------------ plugins --
    @app.get("/api/plugins")
    def plugins(user: User = Depends(current_user), c: Context = Depends(ctx)):
        enabled = c.plugins.enabled_map()
        out = []
        for p in sorted(c.plugins.plugins.values(), key=lambda p: p.order):
            if not enabled[p.id] and not user.is_admin:
                continue
            m = p.manifest(enabled[p.id])
            if user.is_admin:
                m["config"] = p.config(c)
            out.append(m)
        return {"plugins": out, "external_allowed": c.settings.allow_external_plugins}

    @app.post("/api/plugins/{pid}/enabled")
    def set_enabled(pid: str, body: EnableIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
        if pid not in c.plugins.plugins:
            raise HTTPException(404, "unknown_plugin")
        c.plugins.set_enabled(pid, body.enabled)
        c.db.audit(user.username, "plugin_enabled" if body.enabled else "plugin_disabled", {"id": pid})
        return {"ok": True}

    @app.post("/api/plugins/{pid}/config")
    async def set_config(pid: str, request: Request, user: User = Depends(require_admin), c: Context = Depends(ctx)):
        p = c.plugins.plugins.get(pid)
        if p is None:
            raise HTTPException(404, "unknown_plugin")
        body = await request.json()
        if not isinstance(body, dict):
            raise HTTPException(400, "bad_config")
        clean = {}
        for f in p.settings_schema:
            if f["key"] not in body:
                continue
            v = body[f["key"]]
            t = f.get("type")
            if t == "json" and not isinstance(v, (list, dict)):
                raise HTTPException(400, f"bad_value:{f['key']}")
            if t == "bool":
                v = bool(v)
            if t == "number" and not isinstance(v, (int, float)):
                raise HTTPException(400, f"bad_value:{f['key']}")
            if t in {"text", "textarea"}:
                v = str(v)[:10000]
            clean[f["key"]] = v
        stored = c.db.get_setting(f"plugin.{pid}", {}) or {}
        stored.update(clean)
        c.db.set_setting(f"plugin.{pid}", stored)
        c.db.audit(user.username, "plugin_config", {"id": pid, "keys": sorted(clean)})
        return {"ok": True}

    @app.post("/api/plugins/install")
    async def install(file: UploadFile, user: User = Depends(require_admin), c: Context = Depends(ctx)):
        data = await file.read(25 * 1024 * 1024)
        import hashlib

        pid = install_zip(c, data)
        c.db.audit(user.username, "plugin_installed", {"id": pid, "sha256": hashlib.sha256(data).hexdigest()})
        return {"ok": True, "id": pid, "restart_required": True}

    @app.get("/api/plugins/{pid}/ui.js")
    def external_ui(pid: str, _: User = Depends(current_user), c: Context = Depends(ctx)):
        p = c.plugins.plugins.get(pid)
        if not PLUGIN_ID.match(pid) or p is None or p.builtin or not p.ui_path or not p.ui_path.exists():
            raise HTTPException(404, "not_found")
        return FileResponse(p.ui_path, media_type="text/javascript")

    @app.post("/api/restart")
    async def restart(user: User = Depends(require_admin), c: Context = Depends(ctx)):
        c.db.audit(user.username, "restart")
        asyncio.get_running_loop().call_later(0.5, os._exit, 3)  # service manager restarts us
        return {"ok": True}

    # --------------------------------------------------- about & updates --
    @app.get("/api/about")
    async def about(_: User = Depends(current_user), c: Context = Depends(ctx)):
        s = c.settings
        info = {
            "version": __version__,
            "uptime_s": round(time.time() - c.started),
            "managed_by": s.managed_by or None,
            "update_repo": s.update_repo or None,
            "bmc_url": s.bmc_url or None,
            "latest": None,
            "update_available": False,
            "update_pending": s.update_trigger.exists(),
        }
        if s.update_repo:
            cached = c.state.get("latest")
            if not cached or time.time() - cached[1] > 3600:
                try:
                    r = await c.http.get(f"https://api.github.com/repos/{s.update_repo}/releases/latest", timeout=10)
                    tag = r.json().get("tag_name") if r.status_code == 200 else None
                except Exception:  # noqa: BLE001
                    tag = None
                cached = (tag, time.time())
                c.state["latest"] = cached
            info["latest"] = cached[0]
            a, b = _semver(cached[0] or ""), _semver(__version__)
            info["update_available"] = bool(a and b and a > b)
        return info

    @app.post("/api/about/update")
    def request_update(user: User = Depends(require_admin), c: Context = Depends(ctx)):
        s = c.settings
        if s.managed_by == "clusterforge":
            raise HTTPException(409, "managed_by_clusterforge")
        if not s.update_repo:
            raise HTTPException(400, "no_update_repo")
        s.update_trigger.write_text(f"{time.time()} {user.username}\n")
        c.db.audit(user.username, "update_requested")
        return {"ok": True}

    @app.get("/api/audit")
    def audit(limit: int = 200, _: User = Depends(require_admin), c: Context = Depends(ctx)):
        rows = c.db.all("SELECT ts,username,action,detail FROM audit ORDER BY id DESC LIMIT ?", (min(limit, 1000),))
        return [dict(r) for r in rows]

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "version": __version__}

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    return app


async def _prune_loop(c: Context) -> None:
    while True:
        try:
            c.db.prune(c.settings.retention_days)
        except Exception as exc:  # noqa: BLE001
            log.warning("prune failed: %s", exc)
        await asyncio.sleep(3600)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    s = Settings()
    uvicorn.run(create_app(s), host=s.host, port=s.port, proxy_headers=True, forwarded_allow_ips="127.0.0.1")


if __name__ == "__main__":
    main()
