#!/usr/bin/env bash
set -euo pipefail
# Run on the host, alongside the Podman tools container. Ghidra uses its own
# Flatpak Java runtime and can read the same host project/results directories.
exec flatpak run --user --command=sh org.ghidra_sre.Ghidra -c '
  if [ ! -f /var/config/ghidra.properties ]; then
    cp /app/lib/ghidra/support/launch.properties.orig /var/config/ghidra.properties
  fi
  exec /app/lib/ghidra/support/analyzeHeadless "$@"
' sh "$@"
