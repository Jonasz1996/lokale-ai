#!/usr/bin/env bash
# Download a Lokale AI release from GitHub, verify its checksum and run the installer.
#   curl -fsSL https://docs.jbogaert.be/lokale-ai/install.sh | sudo bash
#   curl -fsSL https://docs.jbogaert.be/lokale-ai/install.sh | sudo bash -s -- --version 0.2.2 --port 8095
# Every option other than --version and --repo is passed to deploy/install.sh.
# Offline boxes: download the bundle elsewhere and run deploy/install.sh from it instead.
set -euo pipefail
REPO="${LAI_REPO:-jbogaert-labs/lokale-ai}"
VERSION=""
ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --version) VERSION="${2#v}"; shift ;;
    --repo) REPO="$2"; shift ;;
    *) ARGS+=("$1") ;;
  esac
  shift
done
say() { printf '\033[1;34m[lokale-ai]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[lokale-ai]\033[0m %s\n' "$*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || die "Run as root (sudo bash)."
command -v curl >/dev/null || die "curl not found."
command -v sha256sum >/dev/null || die "sha256sum not found."
if [[ -z $VERSION ]]; then
  # Newest release with a version tag (v1.2.3); other tags are skipped.
  VERSION="$(curl -fsSL "https://api.github.com/repos/$REPO/releases?per_page=30" \
    | sed -nE 's/.*"tag_name": *"v([0-9]+\.[0-9]+\.[0-9]+[^"]*)".*/\1/p' | head -1)"
  [[ -n $VERSION ]] || die "Could not find the latest release of $REPO."
fi
[[ $VERSION =~ ^[0-9]+\.[0-9]+\.[0-9]+([.-][A-Za-z0-9.]+)?$ ]] || die "Odd version: $VERSION"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
BASE="https://github.com/$REPO/releases/download/v$VERSION"
F="lokale-ai-bundle-$VERSION.tar.gz"
say "Downloading Lokale AI $VERSION"
curl -fsSL -o "$TMP/$F" "$BASE/$F"
curl -fsSL -o "$TMP/$F.sha256" "$BASE/$F.sha256"
(cd "$TMP" && sha256sum -c "$F.sha256") || die "Checksum does not match. Nothing installed."
tar -C "$TMP" -xzf "$TMP/$F"
"$TMP/lokale-ai-$VERSION/deploy/install.sh" "${ARGS[@]}"
