"""Private complete pen-payload parser/ready-window oracle and substitution."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from pen_parser_sections import PenSections


def install_reference_pen_parser(r, *, audit=False):
    stats = dict(
        calls=0,
        packets=0,
        ready_checks=0,
        ready_windows=0,
        protocol_updates=0,
        checked_calls=0,
    )
    pending = []
    if audit:
        original_call = r.call

        def checked_call(*args, **kwargs):
            result = original_call(*args, **kwargs)
            while pending:
                pending.pop(0)()
            return result

        r.call = checked_call
    masks = r.read(0x2A3574, "<6I")
    feedback = r.symbol("_ZZN15FeedbackManager8InstanceEvE8instance")
    guard = r.symbol("_ZGVZN15FeedbackManager8InstanceEvE8instance")

    def entry(uc, address, size, unused):
        args = [uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(6)]
        obj = args[0]
        process = address == 0x349D60
        info = args[4] if process else r.read(obj + 0x14, "<Q")[0]
        stage = PenSections(
            bytes(uc.mem_read(obj, 0x7000)),
            bytes(uc.mem_read(info, 0xECEC)),
            r.read(r.read(obj + 0x2C, "<Q")[0], "<2H"),
        )
        if process:
            if args[3] or not args[1] or args[1] > 5000:
                raise ValueError("Unsupported pen payload envelope")
            import struct

            struct.pack_into("<Q", stage.parser, 0x14, info)
            stage.process(bytes(uc.mem_read(args[2], args[1])), args[5])
            stats["packets"] += 1
        else:
            result = stage.ready(masks)
            stats["ready_checks"] += 1
            stats["ready_windows"] += result
        expected = {obj: stage.parser, info: stage.info}
        if stage.protocol_update is not None:
            if not r.read(guard, "<B")[0] & 1:
                raise ValueError("Feedback manager not initialized")
            expected[feedback + 0x348] = bytes([stage.protocol_update])
            stats["protocol_updates"] += 1
        stats["calls"] += 1
        ret = uc.reg_read(arm.UC_ARM64_REG_LR)
        if audit:

            def check_return():
                if not process:
                    assert bool(uc.reg_read(arm.UC_ARM64_REG_X0) & 1) == result, (
                        "parser return",
                        stats,
                    )
                for ptr, data in expected.items():
                    actual = bytes(uc.mem_read(ptr, len(data)))
                    if actual != data:
                        raise AssertionError(
                            (
                                "parser state",
                                stats,
                                hex(ptr - obj),
                                [
                                    (hex(i), a, b)
                                    for i, (a, b) in enumerate(zip(actual, data))
                                    if a != b
                                ][:20],
                            )
                        )
                stats["checked_calls"] += 1

            if ret == r.stop:
                # Unicorn stops before executing the sentinel address. Validate
                # after the outer call returns instead of leaving a dead hook.
                pending.append(check_return)
            else:

                def returned(uc, address, size, unused):
                    uc.hook_del(handle)
                    check_return()

                handle = uc.hook_add(UC_HOOK_CODE, returned, begin=ret, end=ret)
        else:
            for ptr, data in expected.items():
                uc.mem_write(ptr, bytes(data))
            if not process:
                uc.reg_write(arm.UC_ARM64_REG_X0, int(result))
            uc.reg_write(arm.UC_ARM64_REG_PC, ret)

    for address in (0x349D60, 0x34FC38):
        r.uc.hook_add(UC_HOOK_CODE, entry, begin=address, end=address)
    return stats
