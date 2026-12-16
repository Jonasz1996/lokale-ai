"""Catalog plugin: install extra AI services (Docker Compose stacks) on this box.

The catalog ships with the release (lokaleai/catalog/<id>/manifest.json + compose.yml). Installing
goes through the root helper, which only copies catalog entries and only writes declared variables.
Installed services are added to the Services plugin automatically.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..context import Context, User, ctx, current_user, require_admin
from ..helper import call as helper_call
from . import Plugin
from .detect import listening_ports
from .services import unit_active

CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalog"
VALUE_RE = re.compile(r"^[A-Za-z0-9._:/@,+=-]{0,200}$")
SECRET_RE = re.compile(r"^[A-Za-z0-9._:/@,+=~-]{0,512}$")


def check_env(m: dict, given: dict[str, str], installed: dict | None = None) -> dict[str, str]:
    """Validate against the manifest. Returns only declared keys; secrets left empty keep their old value."""
    out = {}
    for var in m.get("env", []):
        key, secret = var["key"], bool(var.get("secret"))
        if key in given:
            val = str(given[key])
        elif installed is not None:
            continue  # keep current value (helper reads it from .env)
        else:
            val = str(var.get("default", ""))
        if not (SECRET_RE if secret else VALUE_RE).match(val):
            raise HTTPException(400, f"bad_value:{key}")
        out[key] = val
    return out


def public_env(m: dict, env: dict[str, str], old: dict | None = None) -> dict:
    """What we keep in the database: plain values, and for secrets only whether they are set."""
    old = old or {}
    out = {}
    for var in m.get("env", []):
        key = var["key"]
        if var.get("secret"):
            out[key] = True if env.get(key) else bool(old.get(key))
        elif key in env:
            out[key] = env[key]
        elif key in old:
            out[key] = old[key]
    return out


def load_catalog(base: Path = CATALOG_DIR) -> dict[str, dict]:
    out = {}
    if base.exists():
        for d in sorted(base.iterdir()):
            try:
                m = json.loads((d / "manifest.json").read_text())
                if m.get("id") == d.name:
                    out[d.name] = m
            except (OSError, ValueError):
                continue
    return out


async def presence(m: dict, ports: set[int]) -> dict:
    """Is this catalog entry already on the machine (installed some other way)? By unit or port."""
    det = m.get("detect") or {}
    units = {u: await unit_active(u) for u in det.get("units") or []}
    port_hits = [p for p in det.get("ports") or [] if p in ports]
    running = any(v == "active" for v in units.values()) or bool(port_hits)
    return {"running": running, "units": units, "ports": port_hits}


def failure_text(res: dict) -> str:
    """Readable reason for a failed helper job: the error code, else the lines that say what went wrong
    (an installer's last progress line such as ">>> Installing ..." alone looks like it is still busy)."""
    if res.get("error"):
        return str(res["error"])
    lines = [ln.strip() for ln in (res.get("out") or "").splitlines() if ln.strip()]
    bad = [ln for ln in lines if any(w in ln.lower() for w in ("error", "failed", "fatal", "not found", "denied", "requires"))]
    pick = bad[-3:] or lines[-3:]
    code = res.get("code")
    head = f"Failed (exit {code})" if code not in (None, 0) else "Failed"
    return (head + ": " + " | ".join(pick))[:400] if pick else head


class InstallIn(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,40}$")
    env: dict[str, str] = Field(default_factory=dict)


class ConfigureIn(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,40}$")
    env: dict[str, str] = Field(default_factory=dict)


class RemoveIn(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,40}$")
    confirm: str = Field(max_length=60)
    purge: bool = False


class CatalogPlugin(Plugin):
    id = "catalog"
    version = "0.1.0"
    order = 60
    name = {"en": "Plugins", "nl": "Plugins"}
    description = {
        "en": "Every feature is a plugin. Turn built-in plugins on or off, and install extra AI services as plugins.",
        "nl": "Elke functie is een plugin. Ingebouwde plugins aan- of uitzetten en extra AI-diensten installeren als plugin.",
    }
    i18n = {
        "en": {
            "builtin": "Active plugins",
            "on_machine": "On this machine",
            "present": "Running on this machine",
            "absent": "Not on this machine",
            "managed_in_services": "Start, stop and restart under Services",
            "protected_note": "Protected: shown only, managed by its own project",
            "update": "Update",
            "not_installable_yet": "Not installable from here yet",
            "kind_native": "native",
            "kind_adopt": "existing app",
            "kind_compose": "container",
            "available": "Available to install",
            "on": "On",
            "settings_in_admin": "Settings: Admin",
            "installed": "Installed",
            "install": "Install",
            "remove": "Remove",
            "purge": "Also delete its data",
            "image": "Image",
            "size": "Download",
            "remove_confirm": "Type the id to remove this service. Its container stops.",
            "busy": "Working…",
            "helper_missing": "The root helper is not running, so nothing can be installed. It comes with the installer.",
            "gpu": "GPU",
            "cpu": "CPU",
            "port": "Port",
            "settings": "Settings",
            "save_restart": "Save and restart",
            "secret_set": "set (leave empty to keep)",
            "secret_empty": "not set",
        },
        "nl": {
            "builtin": "Actieve plugins",
            "on_machine": "Op deze machine",
            "present": "Draait op deze machine",
            "absent": "Niet op deze machine",
            "managed_in_services": "Starten, stoppen en herstarten onder Diensten",
            "protected_note": "Beschermd: alleen getoond, beheerd door zijn eigen project",
            "update": "Bijwerken",
            "not_installable_yet": "Nog niet van hieruit te installeren",
            "kind_native": "native",
            "kind_adopt": "bestaande app",
            "kind_compose": "container",
            "available": "Beschikbaar om te installeren",
            "on": "Aan",
            "settings_in_admin": "Instellingen: Beheer",
            "installed": "Geïnstalleerd",
            "install": "Installeren",
            "remove": "Verwijderen",
            "purge": "Ook de gegevens wissen",
            "image": "Image",
            "size": "Download",
            "remove_confirm": "Typ de id om deze dienst te verwijderen. De container stopt.",
            "busy": "Bezig…",
            "helper_missing": "De root-helper draait niet, dus installeren kan niet. Hij komt mee met de installer.",
            "gpu": "GPU",
            "cpu": "CPU",
            "port": "Poort",
            "settings": "Instellingen",
            "save_restart": "Opslaan en herstarten",
            "secret_set": "ingesteld (leeg laten om te houden)",
            "secret_empty": "niet ingesteld",
        },
    }

    def _installed(self, c: Context) -> dict[str, dict]:
        return c.db.get_setting("catalog.installed", {}) or {}

    def router(self) -> APIRouter:
        r = APIRouter(tags=["catalog"])

        @r.get("/list")
        async def list_(_: User = Depends(current_user), c: Context = Depends(ctx)):
            jobs = c.state.get("catalog_jobs", {})
            ping = await helper_call(c.settings.helper_socket, {"op": "ping"}, timeout=5)
            items = []
            ports = listening_ports()
            for cid, m in load_catalog().items():
                kind = m.get("kind", "compose")
                present = await presence(m, ports) if m.get("detect") else None
                job = dict(jobs[cid]) if cid in jobs else None
                installed = self._installed(c)  # read after the job state, so "done" always comes with its result
                items.append({**m, "kind": kind, "installed": installed.get(cid), "job": job, "present": present})
            return {"helper": bool(ping.get("ok")), "items": items}

        @r.post("/install")
        async def install(body: InstallIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            m = load_catalog().get(body.id)
            if m is None:
                raise HTTPException(404, "not_in_catalog")
            kind = m.get("kind", "compose")
            if kind == "adopt":
                raise HTTPException(400, "not_installable")
            if body.id in self._installed(c) or (m.get("detect") and (await presence(m, listening_ports()))["running"]):
                raise HTTPException(409, "already_installed")
            env = check_env(m, body.env)
            jobs = c.state.setdefault("catalog_jobs", {})
            if jobs.get(body.id, {}).get("status") == "running":
                raise HTTPException(409, "busy")
            jobs[body.id] = {"status": "running", "action": "install", "started": time.time()}
            c.db.audit(user.username, "catalog_install", {"id": body.id})
            c.state.setdefault("tasks", set()).add(asyncio.create_task(self._install(c, m, env)))
            return {"ok": True}

        @r.post("/configure")
        async def configure(body: ConfigureIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            m = load_catalog().get(body.id)
            installed = self._installed(c)
            if m is None or body.id not in installed:
                raise HTTPException(404, "not_installed")
            env = check_env(m, body.env, installed[body.id])
            res = await helper_call(c.settings.helper_socket, {"op": "configure", "id": body.id, "env": env}, timeout=1900)
            c.db.audit(user.username, "catalog_configure", {"id": body.id, "keys": sorted(env), "ok": res.get("ok")})
            if not res.get("ok"):
                raise HTTPException(502, res.get("error") or (res.get("out") or "failed")[-300:])
            installed[body.id]["env"] = public_env(m, env, installed[body.id].get("env"))
            c.db.set_setting("catalog.installed", installed)
            self._add_service(c, m, installed[body.id]["env"])
            return {"ok": True}

        @r.post("/update")
        async def update(body: InstallIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            """Native entries: run the shipped update script (e.g. a newer Ollama). Models stay."""
            m = load_catalog().get(body.id)
            if m is None or m.get("kind") != "native":
                raise HTTPException(400, "not_native")
            env = check_env(m, body.env)
            jobs = c.state.setdefault("catalog_jobs", {})
            if jobs.get(body.id, {}).get("status") == "running":
                raise HTTPException(409, "busy")
            jobs[body.id] = {"status": "running", "action": "update", "started": time.time()}
            c.db.audit(user.username, "catalog_update", {"id": body.id})

            async def run() -> None:
                res = await helper_call(c.settings.helper_socket, {"op": "script", "id": body.id, "action": "update", "env": env})
                ok = bool(res.get("ok"))
                err = None if ok else failure_text(res)
                jobs[body.id].update(finished=time.time(), status="done" if ok else "error", error=err)

            c.state.setdefault("tasks", set()).add(asyncio.create_task(run()))
            return {"ok": True}

        @r.post("/remove")
        async def remove(body: RemoveIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            if body.confirm.strip() != body.id:
                raise HTTPException(400, "confirm_mismatch")
            m = load_catalog().get(body.id) or {}
            if m.get("kind") == "adopt":
                raise HTTPException(400, "not_installable")
            if m.get("kind") == "native":
                req = {"op": "script", "id": body.id, "action": "uninstall", "env": {}}
            else:
                req = {"op": "uninstall", "id": body.id, "purge": body.purge}
            res = await helper_call(c.settings.helper_socket, req)
            c.db.audit(user.username, "catalog_remove", {"id": body.id, "purge": body.purge, "ok": res.get("ok")})
            if not res.get("ok") and res.get("error") != "not_installed":
                raise HTTPException(502, res.get("error") or (res.get("out") or "failed")[-300:])
            installed = self._installed(c)
            installed.pop(body.id, None)
            c.db.set_setting("catalog.installed", installed)
            self._remove_service(c, body.id)
            return {"ok": True}

        return r

    async def _install(self, c: Context, m: dict, env: dict) -> None:
        job = c.state["catalog_jobs"][m["id"]]
        if m.get("kind") == "native":
            req = {"op": "script", "id": m["id"], "action": "install", "env": env}
        else:
            req = {"op": "install", "id": m["id"], "env": env}
        res = await helper_call(c.settings.helper_socket, req)
        job["finished"] = time.time()
        if not res.get("ok"):
            job.update(status="error", error=failure_text(res))
            return
        installed = self._installed(c)
        installed[m["id"]] = {"at": time.time(), "env": public_env(m, env)}
        c.db.set_setting("catalog.installed", installed)
        self._add_service(c, m, env)
        job["status"] = "done"

    def _add_service(self, c: Context, m: dict, env: dict) -> None:
        stored = c.db.get_setting("plugin.services", {}) or {}
        prev = next((s for s in stored.get("services") or [] if s.get("catalog") == m["id"]), {})
        services = [s for s in stored.get("services") or [] if s.get("catalog") != m["id"]]
        port = str(env.get(m.get("port_var") or "", ""))
        health = m.get("health") or ""
        if health.startswith("http"):
            url = health
        else:
            url = f"http://127.0.0.1:{port}{health}" if port and health else ""
        name = m["name"].get("en") if isinstance(m.get("name"), dict) else m["id"]
        desc = m.get("description") or {}
        # Empty purpose: the Services page shows the manifest description in the UI language.
        purpose = prev.get("purpose") or ("" if isinstance(desc, dict) else str(desc))
        services.append({"name": prev.get("name") or name, "url": url, "unit": "", "client": prev.get("client") or name,
                         "catalog": m["id"], "purpose": purpose})  # fmt: skip
        stored["services"] = services
        c.db.set_setting("plugin.services", stored)

    def _remove_service(self, c: Context, cid: str) -> None:
        stored = c.db.get_setting("plugin.services", {}) or {}
        stored["services"] = [s for s in stored.get("services") or [] if s.get("catalog") != cid]
        c.db.set_setting("plugin.services", stored)
