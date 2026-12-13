# Changelog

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
