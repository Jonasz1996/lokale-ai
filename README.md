# Lokale AI

*[Nederlands](README.nl.md)*

A small, fast web interface that shows everything running on your local AI box: which models are
loaded and who uses them, the model library, GPU memory and load over time, requests and tokens per
client, and the health of the AI services around it. Every feature is a plugin.

![Overview](docs/overview.png)

## Features

| Plugin | What it does |
|---|---|
| **Running models** | What Ollama has in memory (VRAM/CPU split, expiry), which clients used it recently, load on demand, unload with typed confirmation. VRAM per model over time. |
| **Model library** | All downloaded models with size, family, quantisation and last user. Download new models with a size estimate against free disk, delete with typed confirmation (refused while loaded). |
| **GPU** | VRAM, load, temperature and power per GPU (nvidia-smi), processes on the GPU with their owner (systemd unit, container or your own label), and an optional time-slot plan per clock hour. |
| **Usage** | Requests, tokens in/out, average and total time per client for 1 h to 30 days. Read-only from Ollama's request log, or exact (model + tokens) through the optional metering proxy. |
| **Services** | Status of the AI services on the box (HTTP health, systemd unit or container, uptime, requests and models in the last 24 h), what each one is used for, discovery, and start/stop/restart with typed confirmation. Protected services stay locked. |
| **Plugins** | Every service is a plugin: install extra AI services (Docker Compose stacks such as Open WebUI, Whisper, Wyoming Whisper/Piper and the ModLab AI worker, or Ollama with its official installer), change settings and API keys later, update and remove them. Apps that already run are detected and managed. Keys live only in the stack's `.env` (0600, root) and are never shown again. |

Core: local login with TOTP MFA (always works on its own), optional OIDC (e.g. Authentik) that only
links to existing accounts, admin/viewer roles, audit log, EN/NL interface (follows the browser
language; switch on the login page or in the menu), About & updates page with
self-update (blocked when ClusterForge manages the install).

### Safety

* Read-only towards other services. Nothing is unloaded, deleted or reconfigured without an explicit
  admin action with MFA, and unload/delete need the model name typed as confirmation.
* The metering proxy is **off** by default. Clients only pass through it once you point them at it.
* Root actions go through a small root helper (`lokale-ai-helper`) with a fixed list of operations.
* No telemetry. Runs as its own unprivileged user with systemd sandboxing.
* Sends its own security headers (CSP, frame-ancestors, nosniff, Referrer-Policy, Permissions-Policy),
  so it is also safe without a reverse proxy. HSTS is off by default because a proxy usually sets it;
  turn it on with `LAI_HSTS=1` when the app itself is served over HTTPS.

## Requirements

Measured on a Debian 13 LXC: Lokale AI itself uses about 80 MB RAM at rest and 3 GB of disk
(including the Python environment). The models are what count.

| | Minimum | Recommended |
|---|---|---|
| CPU | 1 core | a GPU (NVIDIA) or 4+ cores |
| RAM | 512 MB + the size of the model | 8 GB or more, depending on the model |
| Disk | 5 GB + your models | 5 GB + your models |

Model sizes for reference: `qwen3:0.6b` ≈ 0.5 GB, an 8B model ≈ 5-6 GB (in RAM or VRAM when loaded,
and on disk).

## Install (bare metal / LXC)

Needs Debian 12/13 or Ubuntu 22.04+ with systemd and `python3` >= 3.11 (the installer adds
`python3-venv` and `curl` with apt when they are missing). Ollama runs on the same machine: install it
yourself, add `--with-ollama`, or install it later under Plugins. One line, with internet:

```bash
curl -fsSL https://raw.githubusercontent.com/Jonasz1996/lokale-ai/main/deploy/get.sh | sudo bash
```

It downloads the latest release, checks the checksum and runs the installer (options such as
`--port 8095` or `--version 0.2.2` go after `sudo bash -s --`).

### Offline bundle

Download `lokale-ai-bundle-<version>.tar.gz` from the releases, check the `.sha256`, then:

```bash
tar xzf lokale-ai-bundle-<version>.tar.gz
cd lokale-ai-<version>
sudo ./deploy/install.sh            # add --port 8095 to change the port
```

The bundle contains all Python wheels, so no internet access is needed on the box. The first admin
password is written to `/root/lokale-ai-admin.txt`. Log in, set up MFA under Account, change the
password (`--admin-user NAME` chooses the name on a new install). Settings live in `/etc/lokale-ai.env` (see [deploy/lokale-ai.env.example](deploy/lokale-ai.env.example)).

Roll back to the previous version (database included): `sudo /opt/lokale-ai/current/deploy/install.sh --terug`.
Remove: `sudo /opt/lokale-ai/current/deploy/install.sh --verwijder` (data kept; add `--purge` to delete it).
Settings without editing the file: `--set LAI_PUBLIC_URL=https://...` (repeatable).

Managed by ClusterForge: see [docs/clusterforge.md](docs/clusterforge.md) ([Nederlands](docs/clusterforge.nl.md)).

### Docker

```bash
docker run -d --name lokale-ai --network host --gpus all -v lokale-ai:/data \
  -e LAI_PROXY_ENABLED=1 ghcr.io/jonasz1996/lokale-ai:v<version>
```

## Metering proxy

Set `LAI_PROXY_ENABLED=1`. The proxy listens on `LAI_PROXY_PORT` (default 11435) and forwards
everything to Ollama. Point a client at it instead of port 11434 and its requests are counted with
model and tokens. Name clients by IP under Admin > Plugins > Usage, or let them send an
`X-Client-Name` header. Move clients one at a time.

## Plugins

Built-in plugins can be switched on and off and configured under Admin > Plugins. External plugins
(zip with `manifest.json`, `plugin.py`, `ui.js`) can be installed from the dashboard when
`LAI_ALLOW_EXTERNAL_PLUGINS=1`. See [docs/plugins.md](docs/plugins.md) ([Nederlands](docs/plugins.nl.md)).

## Development

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
pytest && ruff check .
python -m tests.fake_ollama 11999 &      # fake Ollama for local testing
LAI_DATA_DIR=./data LAI_OLLAMA_URL=http://127.0.0.1:11999 LAI_NVIDIA_SMI=tests/fixtures/nvidia-smi lokale-ai
```

## License

[AGPL-3.0](LICENSE)
