"""Pinned interior bridges; preserve native Kalman orchestration and leaf calls."""
from unicorn import UC_HOOK_CODE, arm64_const as arm
from touch_kalman_setup import initial_covariance, region_row
from reference_touch_velocity_hook import get_float


def calculate_snr(r, obj, frame, source):
    if source == 1:
        cfg = r.read(0xd2e3e0, '<Q')[0]
        return r.read(cfg+0x3c, '<H')[0], 'source-one', None
    region = r.read(obj+0x1e8, '<Q')[0]
    mode = r.read(region, '<B')[0]
    count = r.read(frame+0x20, '<B')[0]
    thresholds = []
    if mode in (0, 2) and count >= 2:
        ptr = r.read(frame+0x10, '<Q')[0]
        thresholds = r.read(ptr, '<'+str(count-1)+'f')
    # The adapter supports the byte-addressable 256-entry row-map domain.
    row_map = bytes(r.uc.mem_read(region+0x1e4, 256)) if mode not in (0, 2) else ()
    row = region_row(mode, r.read(obj+0x3c, '<f')[0], r.read(obj+0x44, '<f')[0],
                     thresholds, count, row_map)
    snrs = r.read(frame+0x18, '<Q')[0]
    return r.read(snrs+row*2, '<H')[0], 'thresholds' if mode in (0, 2) else 'row-map', row


def calculate_initialization(r, obj, interval):
    index = r.read(obj+0x8c, '<B')[0]
    initialized = r.read(obj+0xda, '<B')[0]
    if initialized != 1:
        if index >= 10:
            raise ValueError('Unsupported process variance index')
        process = r.read(0xd2e400, '<Q')[0]
        covariance = initial_covariance(interval, r.read(process+index*4, '<I')[0])
        r.write(obj+0xb0, '<8f', *(covariance+covariance))
        r.write(obj+0xda, '<B', 1)
    r.uc.reg_write(arm.UC_ARM64_REG_W1, index)
    return initialized != 1


def install_reference_touch_kalman_setup(r):
    stats = dict(snr_calls=0, snr_paths={}, rows={}, initialization_calls=0, initialized=0)
    def replace(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X20)
        if address == 0x5c955c:
            snr, path, row = calculate_snr(r, obj, uc.reg_read(arm.UC_ARM64_REG_X21),
                                           uc.reg_read(arm.UC_ARM64_REG_W19) & 255)
            uc.reg_write(arm.UC_ARM64_REG_W8, snr)
            stats['snr_calls'] += 1
            stats['snr_paths'][path] = stats['snr_paths'].get(path, 0)+1
            if row is not None:
                stats['rows'][row] = stats['rows'].get(row, 0)+1
            resume = 0x5c95f4
        else:
            active = calculate_initialization(r, obj, get_float(uc, arm.UC_ARM64_REG_S8))
            stats['initialization_calls'] += 1
            stats['initialized'] += int(active)
            resume = 0x5c96b0
        uc.reg_write(arm.UC_ARM64_REG_PC, resume)
    for address in (0x5c955c, 0x5c960c):
        r.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
