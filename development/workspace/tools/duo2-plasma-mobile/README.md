# Private Plasma Mobile staging

`stage-deployment.py PLAN stage`, then `migrate`, then `select` run on the Duo
as root. `verify-staged.py PLAN` verifies the resulting state without rebooting.
The plan must pin the running, candidate and retired composefs roots, UKIs,
OCI manifest, protected recovery payloads and the one obsolete input override.
Never reuse a plan against another deployment or retry a partial mutation
without inspecting its backups and the actual boot state.

The staging action archives the older inactive UKI to `/var` to fit the ESP,
retains the running UKI as a named rollback, and restores custom rescue entries
around the bootc transaction. Migration archives the candidate's `/etc`,
removes only the hash-verified old touch launcher override, and enables the
packaged Rust input group exclusively. The live `/etc` remains unchanged.
Selection changes the next boot default; it does not reboot or select a GDM
session. Choose Plasma Mobile in GDM after booting the candidate.

Run local migration tests with:

    python3 -m unittest discover -s tools/duo2-plasma-mobile -p 'test_*.py'

Private trial evidence and the exact plan live under
`artifacts/plasma-mobile-trial/`. Images include private firmware; do not publish.
