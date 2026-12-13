"""Services plugin: health, purpose and start/stop/restart of the AI services on this box."""

from __future__ import annotations

import asyncio
import json
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..context import Context, User, ctx, current_user, require_admin
from ..helper import call as helper_call
from . import Plugin
from .detect import CATALOG, listening_ports, running_units, suggest


class NewService(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(default="", max_length=300, pattern=r"^(https?://.+)?$")
    unit: str = Field(default="", max_length=120, pattern=r"^[A-Za-z0-9@._-]*$")
    client: str = Field(default="", max_length=80)
    purpose: str = Field(default="", max_length=200)


class EditIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    new_name: str = Field(default="", max_length=80)
    purpose: str = Field(default="", max_length=200)
    client: str = Field(default="", max_length=80)


class ForgetIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


async def probe_known(c: Context, ports: set[int]) -> dict[int, bool]:
    """Check whether a known port really answers on the known health path (2xx), so a random app on
    port 8000 is not labelled as vLLM."""

    async def one(item: dict) -> tuple[int, bool]:
        try:
            res = await c.http.get(f"http://127.0.0.1:{item['port']}{item['path']}", timeout=3)
            return item["port"], 200 <= res.status_code < 300
        except Exception:  # noqa: BLE001
            return item["port"], False

    items = [i for i in CATALOG if i["port"] and i["port"] in ports and i.get("probe", True)]
    return dict(await asyncio.gather(*(one(i) for i in items)))


def is_protected(svc: dict, protected: list[str]) -> bool:
    """A service is protected when its name or unit contains any protected entry (case-insensitive)."""
    hay = f"{svc.get('name', '')} {svc.get('unit', '')}".lower()
    return any(p and str(p).lower() in hay for p in protected)


def compose_state(text: str) -> str:
    """Turn `docker compose ps --format json` output (array or one object per line) into active/inactive."""
    rows: list = []
    for line in text.strip().splitlines():
        try:
            val = json.loads(line)
        except ValueError:
            continue
        rows.extend(val if isinstance(val, list) else [val])
    states = [str(r.get("State", "")).lower() for r in rows if isinstance(r, dict)]
    return "active" if states and all(st == "running" for st in states) else "inactive"


class ActionIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    action: str = Field(pattern="^(start|stop|restart)$")
    confirm: str = Field(max_length=80)


class AddIn(BaseModel):
    services: list[NewService] = Field(max_length=50)


async def unit_active(unit: str) -> str:
    if not unit or not all(ch.isalnum() or ch in "@._-" for ch in unit):
        return "unknown"
    try:
        proc = await asyncio.create_subprocess_exec(
            "systemctl", "is-active", unit, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
        )
        out, _ = await asyncio.wait_for(proc.communicate(), 5)
        return out.decode().strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


class ServicesPlugin(Plugin):
    id = "services"
    version = "0.2.0"
    order = 50
    interval = 60
    name = {"en": "Services", "nl": "Diensten"}
    description = {
        "en": "Status of the AI services on this machine, what they are used for and which models they use. Admins can start, stop and restart them (protected services excluded).",
        "nl": "Status van de AI-diensten op deze machine, waarvoor ze dienen en welke modellen ze gebruiken. Beheerders kunnen ze starten, stoppen en herstarten (beschermde diensten niet).",
    }
    settings_schema = [
        {
            "key": "protected",
            "type": "json",
            "default": ["pentest", "orchestrator", "ai-verslag", "aiverslag"],
            "label": {
                "en": "Protected services: never started/stopped from here (matched against name or unit)",
                "nl": "Beschermde diensten: nooit van hieruit starten/stoppen (vergeleken met naam of unit)",
            },
        },
        {
            "key": "services",
            "type": "json",
            "default": [],
            "label": {
                "en": 'Services: [{"name":"Upscaler","url":"http://127.0.0.1:7860/health","unit":"","client":"Upscaler"}]',
                "nl": 'Diensten: [{"name":"Upscaler","url":"http://127.0.0.1:7860/health","unit":"","client":"Upscaler"}]',
            },
        },
    ]
    i18n = {
        "en": {
            "none": "No services configured yet.",
            "detect": "Find services",
            "detect_hint": "Looks at listening ports, running systemd services, GPU processes and Ollama clients. Read-only.",
            "found": "Found",
            "add_selected": "Add selected",
            "nothing_found": "Nothing new found.",
            "source": "Found via",
            "remote": "other machine",
            "start": "Start",
            "stop": "Stop",
            "restart": "Restart",
            "protected": "protected",
            "action_confirm": "Type the service name to {action} it.",
            "managed_by_lai": "installed by Lokale AI",
            "http": "HTTP",
            "unit": "systemd",
            "latency": "Response",
            "requests_24h": "Requests (24h)",
            "uptime": "Up (24h)",
            "models": "Models",
            "purpose": "Used for",
            "edit": "Edit",
            "save": "Save",
            "forget": "Remove from list",
            "forget_hint": "Only removes it from this list. Nothing is stopped.",
            "client_label": "Ollama client name / IP",
            "name": "Name",
        },
        "nl": {
            "none": "Nog geen diensten ingesteld.",
            "detect": "Diensten zoeken",
            "detect_hint": "Kijkt naar open poorten, systemd-diensten, GPU-processen en Ollama-clients. Alleen lezen.",
            "found": "Gevonden",
            "add_selected": "Geselecteerde toevoegen",
            "nothing_found": "Niets nieuws gevonden.",
            "source": "Gevonden via",
            "remote": "andere machine",
            "start": "Starten",
            "stop": "Stoppen",
            "restart": "Herstarten",
            "protected": "beschermd",
            "action_confirm": "Typ de naam van de dienst om hem te {action}.",
            "managed_by_lai": "geïnstalleerd door Lokale AI",
            "http": "HTTP",
            "unit": "systemd",
            "latency": "Antwoord",
            "requests_24h": "Requests (24u)",
            "uptime": "Online (24u)",
            "models": "Modellen",
            "purpose": "Waarvoor",
            "edit": "Bewerken",
            "save": "Opslaan",
            "forget": "Uit lijst",
            "forget_hint": "Haalt hem alleen uit deze lijst. Er wordt niets gestopt.",
            "client_label": "Ollama-clientnaam / IP",
            "name": "Naam",
        },
    }

    async def check(self, c: Context, svc: dict) -> dict:
        out = {"name": svc.get("name", "?"), "http": None, "latency_ms": None, "unit": None}
        url = svc.get("url")
        if url:
            t = time.time()
            try:
                res = await c.http.get(url, timeout=5)
                out["http"] = res.status_code
            except Exception:  # noqa: BLE001
                out["http"] = 0
            out["latency_ms"] = round((time.time() - t) * 1000, 1)
        if svc.get("unit"):
            out["unit"] = await unit_active(svc["unit"])
        elif svc.get("catalog"):
            res = await helper_call(c.settings.helper_socket, {"op": "compose", "id": svc["catalog"], "action": "ps"}, timeout=20)
            out["unit"] = compose_state(res.get("out", "")) if res.get("ok") else "unknown"
        out["up"] = (out["http"] is None or 200 <= (out["http"] or 0) < 500) and out["unit"] in (None, "active")
        return out

    async def collect(self, c: Context) -> None:
        services = self.config(c).get("services") or []
        results = await asyncio.gather(*(self.check(c, s) for s in services if isinstance(s, dict)))
        if results:
            c.db.add_samples([(f"svc.{r['name']}", 1.0 if r["up"] else 0.0) for r in results])

    def router(self) -> APIRouter:
        r = APIRouter(tags=["services"])

        @r.get("/status")
        async def status(_: User = Depends(current_user), c: Context = Depends(ctx)):
            services = [s for s in (self.config(c).get("services") or []) if isinstance(s, dict)]
            results = await asyncio.gather(*(self.check(c, s) for s in services))
            since = time.time() - 86400
            for svc, res in zip(services, results, strict=False):
                row = c.db.one("SELECT AVG(value) AS a FROM samples WHERE series=? AND ts>?", (f"svc.{res['name']}", since))
                res["uptime"] = None if row["a"] is None else round(row["a"] * 100, 1)
                client = svc.get("client") or svc.get("name")
                cnt = c.db.one(
                    "SELECT COUNT(*) AS n, GROUP_CONCAT(DISTINCT model) AS models FROM requests WHERE client=? AND ts>?",
                    (client, since),
                )
                res["requests_24h"] = cnt["n"]
                res["protected"] = is_protected(svc, self.config(c).get("protected") or [])
                res["manageable"] = bool(svc.get("unit") or svc.get("catalog")) and not res["protected"]
                res["catalog"] = svc.get("catalog")
                res["purpose"] = svc.get("purpose") or ""
                res["client"] = svc.get("client") or ""
                res["models"] = [m for m in (cnt["models"] or "").split(",") if m]
            return {"services": results}

        @r.post("/action")
        async def action(body: ActionIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            if body.confirm.strip() != body.name:
                raise HTTPException(400, "confirm_mismatch")
            cfg = self.config(c)
            svc = next((s for s in cfg.get("services") or [] if s.get("name") == body.name), None)
            if svc is None:
                raise HTTPException(404, "unknown_service")
            if is_protected(svc, cfg.get("protected") or []):
                raise HTTPException(403, "service_protected")
            if svc.get("catalog"):
                req = {"op": "compose", "id": svc["catalog"], "action": "up" if body.action == "start" else body.action}
            elif svc.get("unit"):
                req = {"op": "unit", "unit": svc["unit"], "action": body.action}
            else:
                raise HTTPException(400, "not_manageable")
            res = await helper_call(c.settings.helper_socket, req, timeout=300)
            c.db.audit(user.username, f"service_{body.action}", {"name": body.name, "ok": res.get("ok")})
            if not res.get("ok"):
                raise HTTPException(502, res.get("error") or (res.get("out") or "failed")[-300:])
            return {"ok": True}

        @r.get("/detect")
        async def detect(_: User = Depends(require_admin), c: Context = Depends(ctx)):
            gpu = c.plugins.plugins.get("gpu") if c.plugins else None
            owners = []
            if gpu is not None:
                snap = await gpu.snapshot(c)
                owners = sorted({p["owner"] for p in snap.get("processes", []) if p.get("owner")})
            clients = [
                row["client"]
                for row in c.db.all(
                    "SELECT DISTINCT client FROM requests WHERE ts>? ORDER BY client", (time.time() - 30 * 86400,)
                )
            ]
            ports = listening_ports()
            probes = await probe_known(c, ports)
            found = suggest(ports, await running_units(), owners, clients, c.settings.port, probes)
            have = self.config(c).get("services") or []
            keys = {(s.get("name") or "").lower() for s in have} | {s.get("unit") for s in have if s.get("unit")}
            keys |= {s.get("url") for s in have if s.get("url")}
            fresh = [f for f in found if f["name"].lower() not in keys and (not f["unit"] or f["unit"] not in keys)
                     and (not f["url"] or f["url"] not in keys)]  # fmt: skip
            return {"found": fresh}

        @r.post("/add")
        def add(body: AddIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            stored = c.db.get_setting("plugin.services", {}) or {}
            current = list(stored.get("services") or [])
            names = {(s.get("name") or "").lower() for s in current}
            added = []
            for svc in body.services:
                if svc.name.lower() in names:
                    continue
                item = {"name": svc.name, "url": svc.url, "unit": svc.unit, "client": svc.client or svc.name,
                        "purpose": svc.purpose}  # fmt: skip
                current.append(item)
                names.add(svc.name.lower())
                added.append(svc.name)
            if not added:
                raise HTTPException(400, "nothing_to_add")
            stored["services"] = current
            c.db.set_setting("plugin.services", stored)
            c.db.audit(user.username, "services_added", {"names": added})
            return {"ok": True, "added": added}

        @r.post("/edit")
        def edit(body: EditIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            stored = c.db.get_setting("plugin.services", {}) or {}
            current = list(stored.get("services") or [])
            svc = next((s for s in current if s.get("name") == body.name), None)
            if svc is None:
                raise HTTPException(404, "unknown_service")
            new = body.new_name.strip() or body.name
            if new != body.name and any((s.get("name") or "").lower() == new.lower() for s in current):
                raise HTTPException(409, "name_taken")
            svc.update(name=new, purpose=body.purpose.strip(), client=body.client.strip() or svc.get("client") or new)
            stored["services"] = current
            c.db.set_setting("plugin.services", stored)
            c.db.audit(user.username, "service_edited", {"name": body.name, "new_name": new})
            return {"ok": True}

        @r.post("/forget")
        def forget(body: ForgetIn, user: User = Depends(require_admin), c: Context = Depends(ctx)):
            """Remove a service from the list only (nothing is stopped or uninstalled)."""
            stored = c.db.get_setting("plugin.services", {}) or {}
            current = list(stored.get("services") or [])
            svc = next((s for s in current if s.get("name") == body.name), None)
            if svc is None:
                raise HTTPException(404, "unknown_service")
            if svc.get("catalog"):
                raise HTTPException(400, "use_catalog_remove")
            stored["services"] = [s for s in current if s is not svc]
            c.db.set_setting("plugin.services", stored)
            c.db.audit(user.username, "service_forgotten", {"name": body.name})
            return {"ok": True}

        return r
