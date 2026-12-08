"""Complete pen processing orchestration over reconstructed signal algorithms."""

from unicorn import UC_HOOK_CODE, arm64_const as arm
from reference_pen_process_init_hook import run_initialize
from reference_pen_process_reset_hook import run_process_reset, run_no_detection
from reference_pen_process_helpers_hook import run_hover
from reference_pen_common_position_hook import run_common_position
from reference_pen_beacon_helpers_hook import run_beacon_helper
from reference_pen_beacon_flow_hook import make_beacon_flow
from reference_pen_mag_flow_hook import make_mag_process
from reference_pen_pressure_flow_hook import make_pressure_flow
from reference_pen_analog_zero_flow_hook import make_analog_zero_flow
from reference_pen_beacon_transfer_hook import last_voltage
from reference_pen_legacy_input_hook import run_legacy_input
from pen_snr import run_snr


def make_process_flow(r):
    beacon = make_beacon_flow(r)
    magnitudes = make_mag_process(r)
    pressure = make_pressure_flow(r)
    zero = make_analog_zero_flow(r)
    scratch = r.alloc(0x900)
    digital, magin, beaconin, beaconout, zeroin, snr, legacy = (
        scratch,
        scratch + 0x40,
        scratch + 0xB0,
        scratch + 0x500,
        scratch + 0x630,
        scratch + 0x6F0,
        scratch + 0x710,
    )
    get = lambda p, fmt: r.read(p, fmt)[0]

    def contact(obj, out, source):
        cfg = get(obj + 0x1548, "<Q")
        values = r.read(digital, "<2i")
        value = values[0]
        if get(cfg + 0xC, "<B") and get(digital + 0x29, "<B") != 1:
            value = values[int(abs(values[0]) < abs(values[1]))]
        previous = get(source + 0x19, "<B")
        upper = get(cfg + (8 if previous in (2, 4) else 6), "<h")
        lower = get(cfg + (4 if previous in (2, 4) else 10), "<h")
        result = 1 if upper < value else 0 if value < lower else 2
        r.write(out + 0xD8, "<I", result)
        return result

    def beacon_and_snr(obj, out, source):
        r.uc.mem_write(beaconin, bytes(0x448))
        r.uc.mem_write(beaconout, bytes(0x124))
        run_beacon_helper(r, 0x68296C, obj, beaconin, source, out)
        beacon(obj + 0x1450, beaconout, beaconin)
        run_beacon_helper(r, 0x682B70, obj, out, beaconout)
        r.uc.mem_write(snr, bytes(0x18))
        r.write(
            snr,
            "<Q2BHI",
            source + 0x558,
            get(source + 0x18, "<B"),
            get(obj + 0x1698, "<B"),
            0,
            get(out + 0xC4, "<I"),
        )
        r.write(
            snr + 16,
            "<2B",
            (get(source + 8, "<B") + 1) & 255,
            (get(source + 10, "<B") + 1) & 255,
        )
        result = run_snr(
            bytes(r.uc.mem_read(source + 0x558, 0xD90)), bytes(r.uc.mem_read(snr, 0x18))
        )
        r.uc.mem_write(out + 0x150, result)

    def run(obj, out, source):
        r.uc.mem_write(digital, bytes(0x34))
        r.uc.mem_write(magin, bytes(0x68))
        run_initialize(r, obj, out, source)
        r.uc.mem_write(obj + 0x4C, bytes(r.uc.mem_read(source + 0x12EC, 12)))
        mode = get(source + 0x12F8, "<B")
        if mode > 8:
            raise ValueError("processing mode outside state arrays")
        r.write(obj + 0x58, "<B", mode)
        r.write(obj + 0xA4, "<B", get(source + 0x1344, "<B"))
        r.write(obj + 0x80 + mode * 4, "<I", get(source + 0x1320 + mode * 4, "<I"))
        r.write(obj + 0x5C + mode * 4, "<I", get(source + 0x12FC + mode * 4, "<I"))
        if get(source + 0x20, "<B"):
            r.write(obj + 0x80 + mode * 4, "<I", 3)
            if mode < 5 and 1 << mode & 0x16:
                r.write(obj + 0x5C + mode * 4, "<I", 3)
        r.write(out + 0xB0, "<B", mode)
        r.write(
            out + 0xD0,
            "<2I",
            get(obj + 0x5C + get(obj + 0x58, "<B") * 4, "<I"),
            get(obj + 0x80 + get(obj + 0x58, "<B") * 4, "<I"),
        )
        if mode < 3:
            run_beacon_helper(r, 0x663508, obj + 0x1450, obj + 0x18, source)
            if get(out + 0xB0, "<B") == 0:
                r.uc.mem_write(obj + 0x28, bytes(r.uc.mem_read(obj + 0x18, 16)))
            mode = get(out + 0xB0, "<B")
        incoming_mode = get(source + 0x18, "<B")
        if incoming_mode > 8:
            raise ValueError("incoming processing mode outside state arrays")
        inactive = ((get(obj + 0x5C + incoming_mode * 4, "<I") - 2) & 0xFFFFFFFF) < 3
        if mode == 5 and inactive:
            r.write(out + 0x74, "<H", 0)
        if inactive or get(obj + 0x54, "<I") != 1:
            run_no_detection(r, obj, out, source, legacy)
            return
        if mode in (0, 1, 2):
            run_hover(r, obj, out, source)
            run_common_position(r, obj, out, source)
            if mode == 0:
                if get(out + 0xD4, "<i") < 2:
                    magnitudes(obj, out, digital, source, magin)
                contact(obj, out, source)
                beacon_and_snr(obj, out, source)
            else:
                beacon_and_snr(obj, out, source)
                magnitudes(obj, out, digital, source, magin)
                status = contact(obj, out, source)
                r.uc.mem_write(zeroin, bytes(0xB8))
                r.uc.mem_write(zeroin, bytes(r.uc.mem_read(obj + 0x1570, 0x90)))
                r.write(
                    zeroin + 0x90,
                    "<I2B",
                    get(obj + 0x1690, "<I"),
                    get(source + 0x1A, "<B"),
                    get(obj + 0x1698, "<B"),
                )
                r.write(
                    zeroin + 0xA0, "<IH", get(out + 0xA0, "<I"), get(out + 0x74, "<H")
                )
                r.write(zeroin + 0xA8, "<I", status)
                r.write(zeroin + 0xAC, "<Q", get(out + 0x78, "<Q"))
                r.write(zeroin + 0xB4, "<I", get(out + 0x18, "<I"))
                db = get(0xC2E238, "<Q")
                r.write(
                    zeroin + 0x9D,
                    "<2B",
                    get(db + 0x144, "<B"),
                    int(get(source + 0x12E9, "<B") == 1),
                )
                r.write(
                    zeroin + 0x9C, "<B", last_voltage(r, db + 0x2C, zeroin + 0x98) & 1
                )
                # Preserve the native ABI's retained pointer into its ephemeral output slot.
                zeroout = r.uc.reg_read(arm.UC_ARM64_REG_SP) - 0x190
                r.uc.mem_write(zeroout, bytes(0x18))
                zero(obj + 0x1480, zeroin, zeroout)
                r.write(out + 0x14C, "<B", get(zeroin + 0x9E, "<B"))
                r.uc.mem_write(out + 0x134, bytes(r.uc.mem_read(zeroout, 0x18)))
        elif mode == 3:
            r.uc.mem_write(legacy, bytes(0x28))
            state = get(obj + 0x68, "<I")
            r.write(
                legacy,
                "<2Q2B",
                obj + 0x28,
                source + 0x558,
                int(state not in (2, 3, 4)),
                get(source + 0xB8, "<B"),
            )
            run_legacy_input(r, obj + 0xE18, legacy + 0x18, legacy)
            for target, start, size in (
                (0xB8, 4, 4),
                (0xDC, 8, 2),
                (0x1C, 0, 4),
                (0x174, 12, 4),
            ):
                r.uc.mem_write(
                    out + target, bytes(r.uc.mem_read(legacy + 0x18 + start, size))
                )
        elif mode == 4:
            magnitudes(obj, out, digital, source, magin)
        elif mode == 5:
            run_common_position(r, obj, out, source)
            if get(out + 0xD4, "<i") < 2:
                magnitudes(obj, out, digital, source, magin)
            pressure(obj, source, out, digital)
        elif mode == 7:
            run_process_reset(r, obj, out)
        elif mode == 8:
            run_no_detection(r, obj, out, source, legacy)

    return run


def install_reference_pen_process_flow(r):
    run = make_process_flow(r)
    stats = dict(
        calls=0,
        model_data="private calibrated tables and compiled predictors",
        libm="host transcendental replay conventions",
    )

    def replace(uc, address, size, unused):
        run(*(uc.reg_read(getattr(arm, "UC_ARM64_REG_X" + str(i))) for i in range(3)))
        stats["calls"] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    r.uc.hook_add(UC_HOOK_CODE, replace, begin=0x680D2C, end=0x680D2C)
    return stats
