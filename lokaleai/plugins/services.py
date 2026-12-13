"""Services plugin: read-only health of the other AI services on this box."""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends

from ..context import Context, User, ctx, current_user
from . import Plugin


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
            "none": "No services configured yet. Add them under Admin > Plugins > Services.",
            "http": "HTTP",
            "unit": "systemd",
            "latency": "Response",
            "requests_24h": "Requests (24h)",
            "uptime": "Up (24h)",
            "models": "Models",
        },
        "nl": {
            "none": "Nog geen diensten ingesteld. Voeg ze toe onder Beheer > Plugins > Diensten.",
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

        return r
