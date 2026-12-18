# Installation and operation

*[Nederlands](install.nl.md)* · [Back to README](https://github.com/jbogaert-labs/lokale-ai#readme)

## Safety

* Read-only towards other services. Nothing is unloaded, deleted or reconfigured without an explicit
  admin action with MFA, and unload/delete need the model name typed as confirmation.
* The metering proxy is **off** by default. Clients only pass through it once you point them at it.
* Root actions go through a small root helper (`lokale-ai-helper`) with a fixed list of operations.
* No telemetry. Runs as its own unprivileged user with systemd sandboxing.
* Sends its own security headers (CSP, frame-ancestors, nosniff, Referrer-Policy, Permissions-Policy),
  so it is also safe without a reverse proxy. HSTS is off by default because a proxy usually sets it;
  turn it on with `LAI_HSTS=1` when the app itself is served over HTTPS.

## Install (bare metal / LXC)

Needs Debian 12/13 or Ubuntu 22.04+ with systemd and `python3` >= 3.11 (the installer adds
`python3-venv` and `curl` with apt when they are missing). Ollama runs on the same machine: install it
yourself, add `--with-ollama`, or install it later under Plugins. One line, with internet:

```bash
curl -fsSL https://docs.jbogaert.be/lokale-ai/install.sh | sudo bash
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
password (`--admin-user NAME` chooses the name on a new install). Settings live in `/etc/lokale-ai.env` (see [deploy/lokale-ai.env.example](https://github.com/jbogaert-labs/lokale-ai/blob/main/deploy/lokale-ai.env.example)).

Roll back to the previous version (database included): `sudo /opt/lokale-ai/current/deploy/install.sh --terug`.
Remove: `sudo /opt/lokale-ai/current/deploy/install.sh --verwijder` (data kept; add `--purge` to delete it).

The installer speaks English or Dutch: it follows `LAI_LANG` or the system locale (`nl_*` gives Dutch), and `--lang en|nl` (alias `--taal`) picks one, also for the one-line install (`sudo bash -s -- --lang nl`).
Settings without editing the file: `--set LAI_PUBLIC_URL=https://...` (repeatable).

Managed by ClusterForge: see [docs/clusterforge.md](clusterforge.md) ([Nederlands](clusterforge.nl.md)).

### Docker

```bash
docker run -d --name lokale-ai --network host --gpus all -v lokale-ai:/data \
  -e LAI_PROXY_ENABLED=1 ghcr.io/jbogaert-labs/lokale-ai:v<version>
```

## Metering proxy

Set `LAI_PROXY_ENABLED=1`. The proxy listens on `LAI_PROXY_PORT` (default 11435) and forwards
everything to Ollama. Point a client at it instead of port 11434 and its requests are counted with
model and tokens. Name clients by IP under Admin > Plugins > Usage, or let them send an
`X-Client-Name` header. Move clients one at a time.

## Plugins

Built-in plugins can be switched on and off and configured under Admin > Plugins. External plugins
(zip with `manifest.json`, `plugin.py`, `ui.js`) can be installed from the dashboard when
`LAI_ALLOW_EXTERNAL_PLUGINS=1`. See [docs/plugins.md](plugins.md) ([Nederlands](plugins.nl.md)).

## Development

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
pytest && ruff check .
python -m tests.fake_ollama 11999 &      # fake Ollama for local testing
LAI_DATA_DIR=./data LAI_OLLAMA_URL=http://127.0.0.1:11999 LAI_NVIDIA_SMI=tests/fixtures/nvidia-smi lokale-ai
```
