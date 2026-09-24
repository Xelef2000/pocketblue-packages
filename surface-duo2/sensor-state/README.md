# Sensor registry state for bootc

The patched reverse FastRPC daemon writes registry files, a version file and
`temp.json` beneath its device root's `sensors` directory. A bootc image cannot
use the old pmOS arrangement where this state resides in `/usr/share/qcom`.

This helper seeds `/var/lib/surface-duo2/sensors` from the separately provisioned
`/usr/share/qcom/sm8350/Microsoft/surface-duo2/sensors` tree once. Copies are
staged and renamed on the same filesystem under a lock. Existing valid state is
preserved, including across image updates. Missing seeds, special files, symlinks
and incomplete existing state cause a visible failure, not an automatic reset.
The destination is owner-writable; the seed remains unchanged. No proprietary
seed data is included in this package.

The supplied `registry-state.conf` is a **documentation-only integration
template** for the future `surface-duo2-slpi.service`. Its private bind mount
presents the writable sensors directory at the daemon's existing path, retaining
read-only firmware libraries elsewhere. This avoids changing global mounts or
making `/usr` writable. The target firmware directory must exist.

The preparation unit is not preset/enabled. Before installing the drop-in:

- Port and verify the compatible registry/pre-arm daemon.
- Provision the correct device seed through a legally permitted process.
- Validate SELinux access for both the helper and daemon; no permissive-mode
  workaround or broad allow policy is included.
- Verify the private bind mount and real DSP writes on Fedora.
- Verify service ordering, remoteproc recovery and suspend on the device.

Do not import this unit into the current pmOS system. It is Fedora migration
work, not an on-device repair. This package alone does not start sensors.

To reset or migrate calibration later, first stop the sensor services and back
up the state directory. A reviewed migration/reset procedure is still needed;
the helper intentionally has no force-reset option.

Offline checks: `python3 test_sensor_state.py`. These use temporary synthetic
seeds, never real firmware or the phone. They cover initialization, preservation,
failure handling, concurrent calls and read-only source data.
