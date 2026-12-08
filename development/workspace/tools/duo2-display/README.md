# Duo 2 low-brightness fix

The Fedora GNOME trial on November 13 passed minimum-brightness and repeated
slider sweeps on both panels. The earlier pmOS floor of 560 still flickered on
the left; 640 was stable on both. Mutter holds physical brightness at 640 below
that logical value and dims through its color pipeline. Updates run from idle
to avoid the stale/rotated artifacts observed with synchronous color updates.

Package sources: pocketblue-packages/surface-duo2/mutter (duo2.2) and
hardware-config (58). Evidence: artifacts/brightness-flicker-20261113.
This is a GNOME/Mutter fix; it does not implement KWin hybrid dimming.

The deployment scripts specialize the checked Plasma staging workflow for this
image. They require a hash-pinned plan, preserve the current UKI as rollback,
archive the previous inactive UKI to make ESP space, and retain rescue entries.
Only the new deployment's /etc gains a late user-service override that selects
vendor Mutter over the shared home-directory trial override. The running
session and old deployment are unchanged by staging. The six migration tests
verify configuration preservation, provider selection and rejection of changed
retired overrides. Full image verification checks that kernel/initrd/DTB remain
identical and the UKI command line changes only the composefs digest.

After reboot, use the packaged-deployment verifier and check that GNOME maps
/usr/lib64/libmutter-18.so. Remove the shared trial override only after verifying
the vendor package, retaining rollback evidence. Physical login-screen, rotation
and wake checks remain distinct from the accepted user-session slider test.
