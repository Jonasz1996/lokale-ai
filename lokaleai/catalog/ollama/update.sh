#!/bin/sh
# Update Ollama: the official installer upgrades in place; models and the drop-in stay.
exec /bin/sh "$(dirname "$0")/install.sh"
