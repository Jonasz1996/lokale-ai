#!/bin/sh
# Stop and remove the Ollama service, binary and its GPU libraries. Models (e.g. /usr/share/ollama/.ollama/models) are kept.
set -eu
systemctl disable --now ollama 2>/dev/null || true
rm -f /etc/systemd/system/ollama.service
rm -rf /etc/systemd/system/ollama.service.d
systemctl daemon-reload
for b in /usr/local/bin/ollama /usr/bin/ollama; do [ -f "$b" ] && rm -f "$b"; done
for d in /usr/local/lib/ollama /usr/lib/ollama; do [ -d "$d" ] && rm -rf "$d"; done
echo "Ollama removed; models kept."
