"""Partial, memory-only telemetry fixture for the stock pen oracle.

Runs original constructors, counter-allocation prefixes, and derived initializers.
Deliberately omits version-string formatting, telemetry sinks, manager scheduling
and file output. This is NOT a full StatsManager/Android initialization replay.
No counter-update or signal-processing routine is intercepted or disabled.
"""


def initialize_stats_counters(runtime):
    r = runtime
    stats = r.symbol('_ZZN12StatsManager8InstanceEvE8instance')
    guard = r.symbol('_ZGVZN12StatsManager8InstanceEvE8instance')
    if not r.read(guard, '<B')[0] & 1:
        r.call(0x2ed868, stats)
        r.write(guard, '<B', 1)
    # Stop at first StatsBase::Init entry: original group metadata and object
    # pointers have been populated, but formatting/clock setup has not run.
    r.call(0x39f1b4, stats, stop_at=0x3a05b4)
    groups = r.symbol('_ZN19StatsManagerDefines20mTelemetryGroupsInfoE')
    config = r.symbol('PS_CFG_DATA_Zeta')
    chips = r.read(config + 0xcd2, '<B')[0]
    if not 1 <= chips <= 8:
        raise RuntimeError('Unmodeled telemetry chip count')
    # CPU usage telemetry has no measured host/device CPU time in this oracle.
    # All its clock() samples share a declared zero baseline.
    if 'clock' in r.callbacks:
        raise RuntimeError('Refusing to override existing CPU clock fixture')
    r.callbacks['clock'] = lambda *unused: 0
    result = []
    for index in range(24):
        obj = r.call(0x3a0598, stats, index)
        if r.read(obj + 0x10, '<QQQ') != (0, 0, 0):
            raise RuntimeError('Refusing to replace initialized counter storage')
        expected = r.read(groups + index * 3, '<B')[0]
        r.call(0x3a05b4, obj, groups + index * 3, stop_at=0x3a07c4)
        if r.read(obj + 0x50, '<I')[0] != expected:
            raise RuntimeError('Telemetry count mismatch')
        start, end = r.read(obj + 0x10, '<QQ')
        if end - start != chips * 24:
            raise RuntimeError('Telemetry outer vector mismatch')
        for chip in range(chips):
            begin, finish = r.read(start + chip * 24, '<QQ')
            if finish - begin != expected * 8:
                raise RuntimeError('Telemetry counter vector mismatch')
        vtable = r.read(obj, '<Q')[0]
        r.call(r.read(vtable + 16, '<Q')[0], obj)
        result.append({'group': index, 'counters_per_chip': expected, 'chips': chips})
    return result
