#!/bin/sh
# Install or update Ollama with the official installer. Settings go into a drop-in that survives updates.
set -eu
# The official installer needs curl and zstd (newer releases are .tar.zst); add them on Debian/Ubuntu.
need=""
command -v curl >/dev/null || need="$need curl"
command -v zstd >/dev/null || need="$need zstd"
if [ -n "$need" ]; then
  if command -v apt-get >/dev/null; then
    echo "Installing:$need"
    DEBIAN_FRONTEND=noninteractive apt-get update -q >/dev/null && DEBIAN_FRONTEND=noninteractive apt-get install -y -q $need >/dev/null \
      || { echo "ERROR: apt-get install$need failed"; exit 1; }
  else
    echo "ERROR: missing:$need (install it and try again)"; exit 1
  fi
fi
curl -fsSL https://ollama.com/install.sh -o /tmp/ollama-install.sh
OLLAMA_VERSION="${OLLAMA_VERSION:-}" sh /tmp/ollama-install.sh
rm -f /tmp/ollama-install.sh
mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_HOST=%s"\n' "${OLLAMA_HOST:-127.0.0.1:11434}" > /etc/systemd/system/ollama.service.d/10-lokale-ai.conf
systemctl daemon-reload
systemctl enable ollama >/dev/null 2>&1 || true
systemctl restart ollama
sleep 2
for i in $(seq 1 30); do curl -fsS http://127.0.0.1:11434/api/version 2>/dev/null && exit 0; sleep 1; done
echo "Ollama did not answer on 11434"; exit 1
