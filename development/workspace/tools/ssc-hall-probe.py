#!/usr/bin/env python3
"""Record transitions from one explicitly selected Qualcomm SSC Hall SUID."""

import argparse
import os
import signal
import time

import gi

gi.require_version("SSC", "2")
from gi.repository import GLib, SSC  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("index", type=int, choices=(0, 1))
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()

    os.environ["LIBSSC_DISCOVER_ALL"] = "1"
    os.environ["LIBSSC_SUID_INDEX"] = str(args.index)

    loop = GLib.MainLoop()
    state = {"sensor": None, "events": 0}

    def stop(*_unused):
        loop.quit()
        return GLib.SOURCE_REMOVE

    def report(_client, message_id, uid_high, uid_low, payload):
        if message_id != 770:
            return
        state["events"] += 1
        # PyGObject exposes GArray.data as a NUL-terminated string, so only
        # report its trustworthy first byte and full length here. The event
        # sequence, selected SUID, and physical transition provide identity.
        first = ord(payload.data[0]) if payload.data else None
        print(
            f"{time.monotonic():.6f} index={args.index} "
            f"suid={uid_high:016x}:{uid_low:016x} event={state['events']} "
            f"message=770 length={payload.len} first={first!r}",
            flush=True,
        )

    def opened(_source, result, *_unused):
        try:
            state["sensor"].open_finish(result)
            print(f"{time.monotonic():.6f} index={args.index} opened", flush=True)
        except Exception as error:  # pragma: no cover - device diagnostic
            print(f"index={args.index} open-error={error!r}", flush=True)
            loop.quit()

    def ready(_source, result, *_unused):
        try:
            sensor = SSC.Sensor.new_finish(result)
            state["sensor"] = sensor
            print(
                f"{time.monotonic():.6f} index={args.index} selected="
                f"{sensor.get_property('uid-high'):016x}:"
                f"{sensor.get_property('uid-low'):016x}",
                flush=True,
            )
            sensor.get_property("client").connect("report", report)
            sensor.open(None, opened, None)
        except Exception as error:  # pragma: no cover - device diagnostic
            print(f"index={args.index} discovery-error={error!r}", flush=True)
            loop.quit()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    GLib.timeout_add_seconds(args.seconds, stop)
    SSC.Sensor.new("hall", None, ready, None)
    loop.run()
    print(f"{time.monotonic():.6f} index={args.index} stopped events={state['events']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
