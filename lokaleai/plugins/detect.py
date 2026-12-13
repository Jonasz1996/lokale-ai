"""Read-only discovery of AI services on this machine.

Sources (all readable without root): listening TCP ports (/proc/net/tcp*), running systemd
units, processes on the GPU (nvidia-smi) and clients seen in Ollama's request log. Results are
suggestions; the admin decides what to add.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

# Known AI services, matched on port and/or unit name. Generic names only.
CATALOG: list[dict] = [
    {"key": "ollama", "name": "Ollama", "port": 11434, "path": "/api/version", "units": ["ollama"]},
    {"key": "gradio", "name": "AI worker (Gradio / Real-ESRGAN)", "port": 7860, "path": "/", "units": []},
    {"key": "comfyui", "name": "ComfyUI", "port": 8188, "path": "/", "units": ["comfy"]},
    {"key": "a1111", "name": "Stable Diffusion WebUI", "port": 7861, "path": "/", "units": ["webui", "stable-diffusion"]},
    {"key": "openwebui", "name": "Open WebUI", "port": 3000, "path": "/health", "units": ["open-webui"]},
    {"key": "vllm", "name": "vLLM / OpenAI-compatible", "port": 8000, "path": "/v1/models", "units": ["vllm"]},
    {"key": "llamacpp", "name": "llama.cpp server", "port": 8080, "path": "/health", "units": ["llama"]},
    {"key": "whisper", "name": "Whisper", "port": 9000, "path": "/", "units": ["whisper", "ondertitel"]},
    {"key": "pentest", "name": "Pentest orchestrator", "port": 8090, "path": "/", "units": ["orchestrator"]},
    {"key": "aiverslag", "name": "AI-verslag", "port": None, "path": "/", "units": ["aiverslag"]},
    {"key": "modlab", "name": "ModLab AI worker", "port": None, "path": "/", "units": ["modlab"]},
]
AI_UNIT_RE = re.compile(
    r"ollama|aiverslag|whisper|comfy|webui|vllm|llama|esrgan|upscal|modlab|orchestrator|jarvis|tts|stt|ai[-_]", re.I
)
SKIP_PORTS = {22, 25, 53, 111, 123, 631, 4222, 10050}


def listening_ports(proc_root: str = "/proc") -> set[int]:
    ports: set[int] = set()
    for name in ("net/tcp", "net/tcp6"):
        try:
            lines = Path(proc_root, name).read_text().splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            parts = line.split()
            if len(parts) > 3 and parts[3] == "0A":  # LISTEN
                ports.add(int(parts[1].rsplit(":", 1)[1], 16))
    return ports


async def running_units() -> list[str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--plain", "--no-pager",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )  # fmt: skip
        out, _ = await asyncio.wait_for(proc.communicate(), 8)
    except Exception:  # noqa: BLE001
        return []
    return [ln.split()[0] for ln in out.decode(errors="replace").splitlines() if ln.strip()]


def suggest(ports: set[int], units: list[str], gpu_owners: list[str], clients: list[str], own_port: int) -> list[dict]:
    out: list[dict] = []
    used_ports: set[int] = set()
    used_units: set[str] = set()
    for item in CATALOG:
        unit = next((u for u in units if any(k in u.lower() for k in item["units"])), None)
        port_hit = item["port"] in ports if item["port"] else False
        if not unit and not port_hit:
            continue
        svc = {"name": item["name"], "url": "", "unit": unit or "", "client": item["name"], "source": []}
        if port_hit:
            svc["url"] = f"http://127.0.0.1:{item['port']}{item['path']}"
            svc["source"].append(f"port {item['port']}")
            used_ports.add(item["port"])
        if unit:
            svc["source"].append(f"systemd {unit}")
            used_units.add(unit)
        out.append(svc)
    for u in units:
        if u not in used_units and AI_UNIT_RE.search(u) and u != "lokale-ai.service":
            out.append({"name": u.removesuffix(".service"), "url": "", "unit": u, "client": "", "source": [f"systemd {u}"]})
    for owner in gpu_owners:
        if owner and not any(owner in (s["unit"], s["name"]) for s in out):
            out.append({"name": owner, "url": "", "unit": owner if owner.endswith(".service") else "", "client": "",
                        "source": ["GPU"]})  # fmt: skip
    for p in sorted(ports - used_ports - SKIP_PORTS - {own_port}):
        if 1024 <= p < 32768:
            out.append({"name": f"Port {p}", "url": f"http://127.0.0.1:{p}/", "unit": "", "client": "",
                        "source": [f"port {p}"], "unknown": True})  # fmt: skip
    for cl in clients:
        out.append({"name": cl, "url": "", "unit": "", "client": cl, "source": ["Ollama client"], "remote": True})
    return out
