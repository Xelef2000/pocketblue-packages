#!/usr/bin/env python3
"""Resolve one or more Qualcomm SSC data types and print their SUIDs."""

import argparse

import gi

gi.require_version("SSC", "2")
from gi.repository import GLib, SSC  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("data_type", nargs="+")
    parser.add_argument("--timeout", type=int, default=8)
    args = parser.parse_args()

    loop = GLib.MainLoop()
    pending = set(args.data_type)
    failed = set()
    sensors = []

    def finish(data_type: str) -> None:
        pending.discard(data_type)
        if not pending:
            loop.quit()

    def ready(_source, result, data_type: str) -> None:
        try:
            sensor = SSC.Sensor.new_finish(result)
            sensors.append(sensor)
            print(
                f"{data_type}: suid={sensor.get_property('uid-high'):016x}:"
                f"{sensor.get_property('uid-low'):016x}",
                flush=True,
            )
        except Exception as error:  # pragma: no cover - device diagnostic
            failed.add(data_type)
            print(f"{data_type}: unavailable: {error}", flush=True)
        finish(data_type)

    def timed_out() -> bool:
        for data_type in sorted(pending):
            failed.add(data_type)
            print(f"{data_type}: timed out", flush=True)
        pending.clear()
        loop.quit()
        return GLib.SOURCE_REMOVE

    GLib.timeout_add_seconds(args.timeout, timed_out)
    for data_type in args.data_type:
        SSC.Sensor.new(data_type, None, ready, data_type)
    loop.run()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
