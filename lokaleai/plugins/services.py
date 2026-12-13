"""Services plugin: read-only health of the other AI services on this box."""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..context import Context, User, ctx, current_user, require_admin
from . import Plugin
from .detect import listening_ports, running_units, suggest


class NewService(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(default="", max_length=300, pattern=r"^(https?://.+)?$")
    unit: str = Field(default="", max_length=120, pattern=r"^[A-Za-z0-9@._-]*$")
    client: str = Field(default="", max_length=80)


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
    version = "0.1.0"
    order = 50
    interval = 60
    name = {"en": "Services", "nl": "Diensten"}
    description = {
        "en": "Status of the AI services on this machine and which models they use. Read-only.",
        "nl": "Status van de AI-diensten op deze machine en welke modellen ze gebruiken. Alleen lezen.",
    }
    settings_schema = [
        {
            "key": "services",
            "type": "json",
            "default": [],
            "label": {
                "en": 'Services: [{"name":"Upscaler","url":"http://127.0.0.1:7860/health","unit":"","client":"Upscaler"}]',
                "nl": 'Diensten: [{"name":"Upscaler","url":"http://127.0.0.1:7860/health","unit":"","client":"Upscaler"}]',
            },
        }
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
            "http": "HTTP",
            "unit": "systemd",
            "latency": "Response",
            "requests_24h": "Requests (24h)",
            "uptime": "Up (24h)",
            "models": "Models",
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
            "http": "HTTP",
            "unit": "systemd",
            "latency": "Antwoord",
            "requests_24h": "Requests (24u)",
            "uptime": "Online (24u)",
            "models": "Modellen",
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
                res["models"] = [m for m in (cnt["models"] or "").split(",") if m]
            return {"services": results}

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
            found = suggest(listening_ports(), await running_units(), owners, clients, c.settings.port)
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
                item = {"name": svc.name, "url": svc.url, "unit": svc.unit, "client": svc.client or svc.name}
                current.append(item)
                names.add(svc.name.lower())
                added.append(svc.name)
            if not added:
                raise HTTPException(400, "nothing_to_add")
            stored["services"] = current
            c.db.set_setting("plugin.services", stored)
            c.db.audit(user.username, "services_added", {"names": added})
            return {"ok": True, "added": added}

        return r
