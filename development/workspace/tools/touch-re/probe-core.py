#!/usr/bin/env python3
"""Isolated stock detector/tracker initialization with neutral panel alignment.

The stored Zeta project is selected explicitly. This does not claim to recreate
Android's runtime topology, calibration, persistent state or service startup.
"""
import argparse
from stock_runtime import StockRuntime


def initialize_core(library):
    r = StockRuntime(library)
    z = r.symbol('PS_CFG_DATA_Zeta')
    r.write(r.symbol('_ZZN21ConfigurationDataBase8InstanceEvE8instance'), '<Q', z)
    r.write(r.symbol('_ZGVZN21ConfigurationDataBase8InstanceEvE8instance'), '<B', 1)
    panel = r.symbol('_ZZN21PanelAlignmentManager8InstanceEvE8instance')
    r.write(panel + 0x90, '<Q', r.alloc(32))  # model a reader with zero offsets
    r.write(r.symbol('_ZGVZN21PanelAlignmentManager8InstanceEvE8instance'), '<B', 1)
    core, projects = r.alloc(0x19770 * 3), r.alloc(24)
    r.write(r.symbol('_ZN22TouchProcessingManager9instancesE'), '<Q', core)
    r.write(r.symbol('_ZN22TouchProcessingManager17numberOfInstancesE'), '<B', 3)
    r.write(r.symbol('_ZN17ProjectTuningMngr25mppProjectTuningMngrArrayE'), '<Q', projects)
    r.write(r.symbol('_ZN17ProjectTuningMngr17numberOfInstancesE'), '<B', 3)
    for i in range(3):
        init, project = r.alloc(128), r.alloc(0x33d0)
        r.write(projects + i * 8, '<Q', project)
        r.call(0x332e24, 0, init, i)
        r.call(0x5bdb20, project, z + 0x870)
        r.call(0x5c0260, core + i * 0x19770 + 0x19640)
        r.call(0x5d0568, core + i * 0x19770, init, z + 0xc94,
               z + 0x870, z + 0xef4, z + 0xcd0, z + 0x1db4)
        print(f'Initialized topology {i}', flush=True)
    return r, core, projects


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library')
    args = parser.parse_args()
    runtime, _, _ = initialize_core(args.library)
    print('Imports called:', dict(runtime.hook_counts))
