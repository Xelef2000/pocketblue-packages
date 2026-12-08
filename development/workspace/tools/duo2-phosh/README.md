# Phosh deployment staging

`stage-phosh-deployment.py PLAN stage|migrate|select` follows the existing
Duo Composefs/UKI deployment workflow. A pinned plan describes both current
and candidate roots, OCI manifest and all protected boot payload hashes.

The helper validates the candidate OCI blobs, archives the older inactive UKI
and its entries to writable storage, keeps the current UKI as a named rollback,
parks custom rescue entries only during bootc staging, and restores them in a
finally block. The migrate step verifies the inherited input provider (Rust or original fallback), lid policy, GDM,
opt-in markers and the Phoc configuration, then backs up the new deployment's
/etc. It does not change input mappings or enable a different display manager.
Selection sets the next boot's deployment without rebooting or closing GNOME.

`python3 test_stage_phosh.py` checks both input providers, rejects mixed providers, and checks refusal
when the resume opt-in is missing. This is not an on-device desktop test.

Phosh configuration/packaging and unresolved pen/touch trial gates are described
in `../../pocketblue-packages/surface-duo2/phosh/README.md`. The prepared
Phoc mapping example must not be activated in the existing GNOME session.
Private deployment evidence lives in `../../artifacts/phosh-preparation/deployment`.

2026-11-12: installation completed and selected for next reboot at the user's
request, without rebooting. See the private deployment README and
`acceptance.json`. The pre-existing difference between the boot-enabled
original input target and the active Rust runtime is preserved and documented.
