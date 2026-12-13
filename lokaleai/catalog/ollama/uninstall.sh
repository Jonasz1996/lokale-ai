#!/bin/sh
# Stop and remove the Ollama service and binary. Models (e.g. /usr/share/ollama/.ollama/models) are kept.
set -eu
systemctl disable --now ollama 2>/dev/null || true
rm -f /etc/systemd/system/ollama.service
rm -rf /etc/systemd/system/ollama.service.d
systemctl daemon-reload
for b in /usr/local/bin/ollama /usr/bin/ollama; do [ -f "$b" ] && rm -f "$b"; done
echo "Ollama removed; models kept."
