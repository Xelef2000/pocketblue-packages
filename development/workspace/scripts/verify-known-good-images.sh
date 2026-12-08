#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
manifest=$(find "$root/artifacts" -path '*/partition-backups/SHA256SUMS.tsv' -print -quit)
test -n "$manifest"
awk -F '\t' 'NF >= 3 {print $3 "  " $1 ".img"}' "$manifest" | (cd "$(dirname "$manifest")" && sha256sum -c -)
