#!/bin/sh
# Install or update Ollama with the official installer. Settings go into a drop-in that survives updates.
set -eu
command -v curl >/dev/null || { echo "curl missing"; exit 1; }
curl -fsSL https://ollama.com/install.sh -o /tmp/ollama-install.sh
OLLAMA_VERSION="${OLLAMA_VERSION:-}" sh /tmp/ollama-install.sh
rm -f /tmp/ollama-install.sh
mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_HOST=%s"\n' "${OLLAMA_HOST:-127.0.0.1:11434}" > /etc/systemd/system/ollama.service.d/10-lokale-ai.conf
systemctl daemon-reload
systemctl enable ollama >/dev/null 2>&1 || true
systemctl restart ollama
for i in $(seq 1 30); do curl -fsS http://127.0.0.1:11434/api/version && exit 0; sleep 1; done
echo "Ollama did not answer on 11434"; exit 1
