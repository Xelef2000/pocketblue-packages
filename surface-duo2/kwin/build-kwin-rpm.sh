#!/bin/bash
# Build the Surface Duo 2 KWin RPM. Run on a Fedora 44 AArch64 builder.
set -euo pipefail

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
top=${KWIN_RPM_TOPDIR:-$HOME/rpmbuild}
sources="$top/SOURCES"

command -v rpmbuild >/dev/null || {
    echo 'rpmbuild is missing; install rpm-build and the spec build dependencies' >&2
    exit 1
}
test "$(uname -m)" = aarch64 || {
    echo 'This package targets aarch64. Build it on the Duo or an AArch64 builder.' >&2
    exit 1
}

test -f "$sources/kwin-6.8.2.tar.xz" || {
    echo "missing $sources/kwin-6.8.2.tar.xz (extract it from kwin-6.8.2-3.fc44.src.rpm)" >&2
    exit 1
}

cp -f "$here/c9d720793bbcef9483ab290673032d39441c0e6f.patch" "$sources/"
cp -f "$here/macros.kwin.in" "$sources/"
cp -f "$here/kwin-6.8.2.tar.xz.sig" "$sources/"
cp -f "$here"/patches/*.patch "$sources/"

# The emulated builder cannot load the AArch64 annobin plugin into its native
# cc1; keep the normal Fedora flags everywhere else.
defines=()
if [[ ${KWIN_EMULATED_BUILDER:-0} = 1 ]]; then
    defines+=(--undefine _annotated_build --define '_lto_cflags %{nil}')
fi

rpmbuild -ba \
    --define "_topdir $top" \
    --define '_smp_mflags -j8' \
    "${defines[@]}" \
    "$here/kwin.spec"

echo
echo 'Built packages:'
find "$top/RPMS" -name 'kwin*-6.8.2-3.fc44.duo2.1.aarch64.rpm' -print
