#!/usr/bin/env bash
# Self-update, started by lokale-ai-update.path when the web interface asks for it.
# Downloads the latest release bundle from LAI_UPDATE_REPO, checks its sha256 and runs install.sh.
set -euo pipefail
DATA="${LAI_DATA_DIR:-/var/lib/lokale-ai}"
TRIGGER="$DATA/update.request"
log() { logger -t lokale-ai-update "$*"; echo "$*"; }
trap 'rm -f "$TRIGGER"' EXIT

if [[ "${LAI_MANAGED_BY:-}" == "clusterforge" ]]; then
  log "Managed by ClusterForge: self-update refused. Update via ClusterForge."
  exit 0
fi
REPO="${LAI_UPDATE_REPO:-jbogaert-labs/lokale-ai}"
[[ "$REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || { log "LAI_UPDATE_REPO not set or invalid."; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"; rm -f "$TRIGGER"' EXIT
api="https://api.github.com/repos/$REPO/releases/latest"
json="$(curl -fsSL "$api")"
url="$(printf '%s' "$json" | python3 -c 'import json,sys;a=[x["browser_download_url"] for x in json.load(sys.stdin)["assets"] if x["name"].endswith(".tar.gz") and "bundle" in x["name"]];print(a[0] if a else "")')"
[[ -n "$url" ]] || { log "No bundle asset in the latest release."; exit 1; }
curl -fsSL -o "$TMP/bundle.tar.gz" "$url"
curl -fsSL -o "$TMP/bundle.sha256" "$url.sha256"
want="$(awk '{print $1}' "$TMP/bundle.sha256")"
got="$(sha256sum "$TMP/bundle.tar.gz" | awk '{print $1}')"
[[ "$want" == "$got" ]] || { log "sha256 mismatch, update aborted."; exit 1; }
mkdir "$TMP/x"
tar -xzf "$TMP/bundle.tar.gz" -C "$TMP/x"
dir="$(find "$TMP/x" -mindepth 1 -maxdepth 1 -type d | head -1)"
log "Installing $(basename "$dir")"
bash "$dir/deploy/install.sh"
