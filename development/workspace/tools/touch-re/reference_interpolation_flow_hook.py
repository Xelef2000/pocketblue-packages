"""Private continuous-state bridge for the owned complete interpolation flow.

The scalar state and queued reports are imported once per object. Caller-owned
geometry, diagnostic reset counters, new reports and time remain explicit inputs.
Audit mode compares native execution; replacement mode skips its four entries.
This is a pinned research ABI adapter, not a deployed pen driver.
"""

import struct
from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_interpolation_flow import PenReport, InterpolationProfile
from pen_interpolation_reset import PersistentInterpolation


def install_reference_interpolation_flow(r, *, audit=False):
    states = {}
    stats = dict(
        imports=0,
        calls=0,
        resets=0,
        mode_resets=0,
        angle_resets=0,
        reports=0,
        external_counter_resets=0,
    )

    def read_chain(ptr):
        nodes = []
        while ptr:
            if ptr in nodes or len(nodes) >= 4096:
                raise ValueError("Invalid report chain")
            nodes.append(ptr)
            ptr = r.read(ptr + 0x18, "<Q")[0]
        return nodes

    def check(ptr, data, label):
        actual = bytes(r.uc.mem_read(ptr, len(data)))
        assert actual == data, (
            label,
            stats["calls"],
            [(hex(i), a, b) for i, (a, b) in enumerate(zip(actual, data)) if a != b][
                :20
            ],
        )

    def entry(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        running = address == 0x5EAE74
        if obj not in states:
            if not running:
                return
            original = bytes(uc.mem_read(obj, 0x118))
            cfg, manager, head = struct.unpack_from("<3Q", original)
            pointers = {}
            pending = []
            for ptr in read_chain(head):
                item = PenReport(bytes(uc.mem_read(ptr, 0xC0)))
                pending.append(item)
                pointers[id(item)] = ptr
            stat_ptr = uc.reg_read(arm.UC_ARM64_REG_X4)
            profile = InterpolationProfile(
                r.read(cfg + 0x30, "<f")[0],
                r.read(cfg + 0x6C, "<H")[0],
                r.read(cfg + 0x8B, "<B")[0],
            )
            flow = PersistentInterpolation(
                original, pending, profile, r.read(stat_ptr + 5, "<4I")
            )
            states[obj] = (flow, pointers, original[:0x20], manager, stat_ptr)
            stats["imports"] += 1
        flow, pointers, header, manager, stat_ptr = states[obj]
        check(obj + 0x20, flow.data[0x20:], "between-call scalar state")
        assert read_chain(r.read(obj + 0x10, "<Q")[0]) == [
            pointers[id(item)] for item in flow.pending
        ]
        touched = list(flow.pending)
        for item in touched:
            actual = bytearray(uc.mem_read(pointers[id(item)], 0xC0))
            actual[0x18:0x20] = bytes(8)
            assert actual == item.data, ("between-call pending report", stats["calls"])
        # Diagnostic counters belong to the caller, which clears them before
        # ResetState during a pen-session reset. They are not interpolation state.
        if not running:
            counters = r.read(stat_ptr + 5, "<4I")
            if tuple(flow.statistics) != counters:
                assert counters == (0, 0, 0, 0), (
                    "Unexpected caller counter mutation",
                    counters,
                )
                flow.statistics = list(counters)
                stats["external_counter_resets"] += 1
        output = []
        flow.freed = []
        if running:
            first = uc.reg_read(arm.UC_ARM64_REG_X1)
            noisy = uc.reg_read(arm.UC_ARM64_REG_W2)
            bounds = uc.reg_read(arm.UC_ARM64_REG_X3)
            assert stat_ptr == uc.reg_read(arm.UC_ARM64_REG_X4)
            check(
                stat_ptr + 5, struct.pack("<4I", *flow.statistics), "triangle counters"
            )
            incoming = []
            for ptr in read_chain(first):
                item = PenReport(bytes(uc.mem_read(ptr, 0xC0)))
                incoming.append(item)
                pointers[id(item)] = ptr
            touched.extend(incoming)
            output = flow.push(
                incoming,
                noisy_mode=noisy,
                bounds=r.read(bounds, "<4i"),
                clock=r.callbacks["_ZNSt3__16chrono12steady_clock3nowEv"],
            )
            stats["calls"] += 1
            stats["reports"] += len(output)
        elif address == 0x5EACA4:
            flow.reset_buffers()
            stats["resets"] += 1
        elif address == 0x5EAC60:
            flow.reset_mode()
            stats["mode_resets"] += 1
        else:
            flow.reset_angles(uc.reg_read(arm.UC_ARM64_REG_W1) & 1)
            stats["angle_resets"] += 1
        expected = {pointers[id(item)]: bytearray(item.data) for item in touched}
        free_head = r.read(manager + 0xC80, "<Q")[0]
        for item in flow.freed:
            ptr = pointers[id(item)]
            struct.pack_into("<Q", expected[ptr], 0x18, free_head)
            free_head = ptr
        for items in (flow.pending, output):
            for i, item in enumerate(items):
                struct.pack_into(
                    "<Q",
                    expected[pointers[id(item)]],
                    0x18,
                    pointers[id(items[i + 1])] if i + 1 < len(items) else 0,
                )
        state = bytearray(header) + flow.data[0x20:]
        struct.pack_into(
            "<2Q",
            state,
            0x10,
            pointers[id(flow.pending[0])] if flow.pending else 0,
            pointers[id(flow.pending[-1])] + 0x18 if flow.pending else obj + 0x10,
        )
        expected[obj] = state
        expected[manager + 0xC80] = struct.pack("<Q", free_head)
        expected[stat_ptr + 5] = struct.pack("<4I", *flow.statistics)
        result = pointers[id(output[0])] if output else 0

        def returned(uc, address, size, unused):
            uc.hook_del(handle)
            if running:
                assert uc.reg_read(arm.UC_ARM64_REG_X0) == result, (
                    "return",
                    stats["calls"],
                )
            for ptr, data in expected.items():
                check(ptr, data, "return state " + hex(ptr - obj))
            retained = {id(item): pointers[id(item)] for item in flow.pending}
            pointers.clear()
            pointers.update(retained)

        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        if audit:
            handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
        else:
            for ptr, data in expected.items():
                uc.mem_write(ptr, bytes(data))
            if running:
                uc.reg_write(arm.UC_ARM64_REG_X0, result)
            uc.reg_write(arm.UC_ARM64_REG_PC, ret)
            retained = {id(item): pointers[id(item)] for item in flow.pending}
            pointers.clear()
            pointers.update(retained)

    for address in (0x5EAE74, 0x5EACA4, 0x5EAC60, 0x5EC240):
        r.uc.hook_add(UC_HOOK_CODE, entry, begin=address, end=address)
    return stats
