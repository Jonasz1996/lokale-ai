#!/bin/sh
# Install or update Ollama with the official installer. Settings go into a drop-in that survives updates.
# OLLAMA_HOST empty = keep the address from the existing drop-in (default 127.0.0.1:11434 on a new install).
set -eu
DROPIN=/etc/systemd/system/ollama.service.d/10-lokale-ai.conf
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
host="${OLLAMA_HOST:-}"
if [ -z "$host" ] && [ -f "$DROPIN" ]; then
  host="$(sed -n 's/^Environment="OLLAMA_HOST=\(.*\)"$/\1/p' "$DROPIN" | tail -1)"
fi
host="${host:-127.0.0.1:11434}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL https://ollama.com/install.sh -o "$tmp/ollama-install.sh"
OLLAMA_VERSION="${OLLAMA_VERSION:-}" sh "$tmp/ollama-install.sh"
mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_HOST=%s"\n' "$host" > "$DROPIN"
systemctl daemon-reload
systemctl enable ollama >/dev/null 2>&1 || true
systemctl restart ollama
# Health check on the address Ollama listens on (0.0.0.0 / [::] -> this machine).
addr="${host#http://}"
port="${addr##*:}"
ip="${addr%:*}"
case "$ip" in ""|0.0.0.0|"[::]"|"::") ip=127.0.0.1 ;; esac
[ "$port" = "$addr" ] && port=11434
sleep 2
for i in $(seq 1 30); do curl -fsS "http://$ip:$port/api/version" 2>/dev/null && exit 0; sleep 1; done
echo "ERROR: Ollama did not answer on $ip:$port"; exit 1
