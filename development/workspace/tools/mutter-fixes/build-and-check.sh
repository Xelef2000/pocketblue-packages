#!/bin/sh
# Run inside the isolated Fedora 44 ARM64 builder, after installing builddeps.
set -eu
ulimit -c 0
rpmbuild -bp /root/rpmbuild/SPECS/mutter.spec
source_dir=$(find /root/rpmbuild/BUILD -type d -name mutter-50.5 | head -1)
test -n "$source_dir"
cd "$source_dir"
patch -p1 < /work/tablet-proximity-out-regression.patch
meson setup /root/mutter-proximity-build --prefix=/usr --libdir=lib64 --buildtype=debugoptimized -Degl_device=true -Dtests=enabled -Dintrospection=false -Ddocs=false
meson compile -C /root/mutter-proximity-build -j 8 tablet-proximity-out-test
set +e
/root/mutter-proximity-build/src/tests/tablet-proximity-out-test > /work/unpatched-test.log 2>&1
before=$?
set -e
printf 'Unpatched exit status: %s\n' "$before"
# The old implementation must actually reproduce SIGSEGV, not a setup failure.
test "$before" -eq 139
patch -p1 < /work/guard-tablet-proximity-out.patch
meson compile -C /root/mutter-proximity-build -j 8 tablet-proximity-out-test
/root/mutter-proximity-build/src/tests/tablet-proximity-out-test > /work/patched-test.log 2>&1
cat /work/patched-test.log
