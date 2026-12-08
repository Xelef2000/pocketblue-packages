# Duo 2 development source snapshot (2026-12-08)

`workspace/` preserves the authored tools, Rust crates, scripts, configurations,
patches and investigation notes that previously lived beside the two Git repos.
Build outputs, binary test fixtures/captures, private device images/firmware and calibration
archives are excluded. Historical notes describe experiments and old device
state; use Pocketblue's current `devices/microsoft-surface-duo2/FLASHING.md`
for installation status.

Some package build helpers expect these source directories in the parent of
`pocketblue-packages`. For a new checkout, copy the required directories from
`development/workspace/` into that parent workspace, alongside `pocketblue` and
`pocketblue-packages`. Inspect existing destinations before copying. This
snapshot does not include private build inputs or a ready-to-flash image.
Rust detector/calibration profiles and proprietary Android libraries are not
provided as a distributable runtime by this snapshot. Observe each component's
license; this archive does not grant rights to third-party material.

`patches/bases.json` records the local kernel/Project Mu base commits. Each
matching patch includes tracked changes plus new driver source files. To
reconstruct an experimental tree, obtain its upstream repository, check out
the recorded base, run `git apply --check /path/to/NAME.patch`, then apply it.
These patches preserve work in progress; the supported RPM kernel recipe is
still `surface-duo2/kernel`, not either research kernel snapshot. Build
artifacts under the experimental kernel's `out/` are deliberately excluded.
Vendor reference repositories and their sparse-checkout deletions are not
project changes and have not been committed to their upstream remotes.
