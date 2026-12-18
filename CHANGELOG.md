# Changelog

## 0.3.7

Server and installer fully bilingual (EN/NL):

- Audit log on the Admin page shows every action in the UI language (was the raw code such as `catalog_install`); the code stays visible as a tooltip.
- Errors that carry tool output are no longer English-only: a failed plugin install, update, removal or service action shows "Failed"/"Mislukt" followed by the exit code and the relevant output lines, and errors passed on from Ollama start with "Ollama returned an error"/"Ollama gaf een fout". A bare 404 from the API is translated too.
- Model downloads show their progress ("Fetching manifest", "Downloading", "Verifying", ...) in the UI language instead of Ollama's English status lines.
- Installer (`install.sh`, and the one-line `get.sh`) speaks English or Dutch: it follows `LAI_LANG` or the system locale (`nl_*`), or choose with `--lang en|nl` (alias `--taal`). `--help` is available in both languages.
- Container image: published as `ghcr.io/jbogaert-labs/lokale-ai` with both `v<version>` and `latest` tags; docker-compose.yml and the docs point to the organisation image (was the old `jonasz1996` image).
- New tests keep audit actions and error codes translated in both languages.

## 0.3.6

Web app fully bilingual (EN/NL):

- Services installed from the catalog show their name and "Used for" text in the UI language (was always English). Existing installs switch automatically; text you wrote yourself stays as it is.
- The last fixed labels in the UI are translated too ("plugin" chip on Services, "Model" column on Models and Ollama).
- New test `tests/test_i18n.py` keeps the EN and NL texts in step: core dictionaries, plugin texts, catalog manifests and every `t('…')` key used in the UI.

## 0.3.5

- Ollama plugin (and `--with-ollama`): installs `zstd` and `curl` with apt when missing; the official installer needs zstd on a bare Debian.
- A failed plugin install or update shows the error lines and exit code instead of the installer's last progress line.

## 0.3.4

Fixes from the one-line install test on a fresh Debian 13:

- Releases are tagged `v<version>` (a release was published as `main`), and `get.sh` picks the newest `v` release.
- The installer adds `python3-venv` and `curl` with apt when missing, and falls back to PyPI when the bundled wheels do not fit the Python version. The bundle now also carries wheels for Python 3.14.
- `--with-ollama` installs Ollama with the official installer; without it the installer and the Ollama/Models pages point to the Ollama plugin.
- Language switch (EN/NL) on the login page; the default follows the browser language.
- Admin page shows a notice with a link to Account when MFA is not set up yet (was a silent 403).
- Free disk space is shown even when the models directory is not configured.

## 0.3.3

- Security headers sent by the app itself, also without a reverse proxy: stricter CSP (`object-src 'none'`, `base-uri 'none'`, `form-action 'self'`), Permissions-Policy, Cross-Origin-Opener/Resource-Policy. HSTS optional with `LAI_HSTS=1` (off by default because a proxy such as NPM sets it).
- Fully bilingual EN/NL: every error code from the API has an English and Dutch message (was shown as a raw code), validation and network errors are translated, the "Name" column in Services is translated. A test keeps error codes and translations in step.
- Dutch documentation: README.nl.md complete (Docker, plugins, development), docs/clusterforge.nl.md, docs/plugins.nl.md, SECURITY.md in both languages.

## 0.3.2

Bugfixes from the production web check:

- Services: Ollama clients (IP addresses such as 127.0.0.1) are no longer listed as services; they stay under Usage. Existing client rows are tidied away automatically.
- Services: the Ollama row counts all its requests (was 0).
- Plugins: the old own LLM API is no longer offered as a catalog entry.
- GPU: a process whose PID lives in another namespace (LXC) no longer shows as "[Not Found]"; it is attributed to Ollama when Ollama has a model loaded.
- Models: total size counts a model with two tags once; a hint explains that "Last used by" needs the metering proxy.
- Overview: tokens show "–" with "metering proxy off" instead of 0 when the proxy is off.
- Updates: the update repository defaults to Jonasz1996/lokale-ai.
- Installer: `--admin-user NAME` sets the name of the first admin on new installs.

## 0.3.1

- Catalog: ModLab AI worker is now installable (image `ghcr.io/jonasz1996/modlab-ai-worker:1.0.0`, uses the host NVIDIA driver without nvidia-container-toolkit). An existing install is still detected and managed.

## 0.3.0

- Every service is a plugin in the Plugins page: "On this machine" (installed or already running) and "Available to install".
- New catalog kinds: **native** (installed with a shipped script, e.g. Ollama with the official installer; models are never deleted) and **existing app** (detected by unit/port and managed from Services, e.g. an own LLM API, the ModLab worker; protected apps such as AI report and the pentest orchestrator are shown only).
- Services: a "plugin" link per row, start/stop/restart for existing compose stacks declared in the catalog, "Used by" shown as a list with "this machine" translated.

## 0.2.3

- Standalone install in one line: `deploy/get.sh` downloads a release, checks the checksum and installs.
- Installer: `--set LAI_*=value` (settings without editing the file), `--no-firewall`, `--verwijder`/`--uninstall` (with `--purge`).
- docs/clusterforge.md: full ClusterForge role specification (parameters, install/update, health, backup, rollback).
- CI tests a full systemd install, update, rollback and removal.

## 0.2.2

- Services: an old generic entry on the same local port as a recognised service is removed automatically.

## 0.2.1

- Services keep themselves up to date: new AI services (known products and AI systemd units such as an own LLM API) are added automatically, services whose unit is gone are removed, and port-only guesses that do not answer like that product disappear. Removed by hand stays removed.
- "Used for" is filled automatically (known products, the unit's own systemd description) and a new "Used by" column shows who uses a service (for Ollama: the clients of the last 7 days, by name).
- Renaming a client IP in Services also names it in Usage.
- The Catalog page is now "Plugins": all active plugins with on/off, and the services you can install.

## 0.2.0

- New root helper (`lokale-ai-helper.service`, unix socket, fixed operations only). The web app itself stays unprivileged.
- Services: start, stop and restart with typed confirmation. Protected services (default: pentest, orchestrator, AI-verslag) cannot be touched from here. Each service has a "Used for" description, can be renamed or removed from the list.
- Find services: known ports only count when the health path really answers, and unit names match whole words (no more "llama.cpp" on `ollama.service`).
- New plugin Catalog: install AI services as Docker Compose stacks (Open WebUI, Whisper ASR, Wyoming Whisper, Wyoming Piper), change their settings later, remove them. API keys are stored only in the stack's `.env` (mode 0600, root) and are never shown again.

## 0.1.2

- Services: "Find services" discovers AI services on the box (listening ports, systemd units, GPU processes, Ollama clients) and adds the selected ones. Runs automatically when no services are configured yet.

## 0.1.1

- Model library no longer fails when Ollama's model folder is not readable for the service user.
- OIDC works with public clients (PKCE, no secret).
- Installer opens the web port in an active ufw for private networks.
- Login page no longer shows an empty sidebar.

## 0.1.0 (unreleased)

First version: core (local login + TOTP, optional OIDC linking, roles, audit log, EN/NL, About &
updates with self-update and ClusterForge block), plugin system (built-in + external zip), plugins
Running models, Model library, GPU, Usage (log reader + optional metering proxy) and Services.
Offline install bundle with rollback, Docker image.
