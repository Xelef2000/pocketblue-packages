#!/usr/bin/env bash
# Build the Surface Duo 2 (Zeta) Project Mu firmware in the isolated Ubuntu box.
set -euo pipefail

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mu_root="$repo_root/mu_andromeda_platforms"

exec distrobox enter --name db_mu --clean-path -- bash -lc '
set -euo pipefail
cd "$1"
export CLANGPDB_BIN=/usr/bin
export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-
.venv-db_mu/bin/python Platforms/SurfaceDuo2Pkg/PlatformBuild.py TARGET=RELEASE
sha256sum Build/SurfaceDuo2Pkg/RELEASE_CLANGPDB/FV/SM8350_EFI.fd
' bash "$mu_root"
