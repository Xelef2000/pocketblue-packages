"""Owned complete per-track Kalman covariance and gain update."""
from dataclasses import dataclass
import struct
from touch_kalman import velocity_bucket, select_indexes, update_axis
from touch_kalman_setup import initial_covariance, region_row


@dataclass(frozen=True)
class TrackerKalmanProfile:
    period: int
    half_period: int
    speed_thresholds: tuple
    snr_thresholds: tuple
    process_variances: tuple
    measurements: tuple
    single_measurement: float
    separation_floor: float
    single_snr: int
    region_mode: int
    row_map: bytes


def update_kalman(store, index, *, profile, interval, source, thresholds, snrs, count):
    record = bytearray(store.records[index])
    read = lambda offset, fmt: struct.unpack_from('<'+fmt, record, offset)[0]
    counter, first, second, selected = velocity_bucket(record[0xd9],
        *struct.unpack_from('<2f', record, 0x74), read(0x48, 'f'), profile.period, profile.half_period)
    record[0xd9] = counter
    struct.pack_into('<3f', record, 0x70, selected, first, second)
    if source == 1:
        snr = profile.single_snr
    else:
        row = region_row(profile.region_mode, read(0x3c, 'f'), read(0x44, 'f'),
                         thresholds, count, profile.row_map)
        snr = snrs[row]
    struct.pack_into('<H', record, 0x88, snr)
    velocity_index, snr_index = select_indexes(selected, snr, source,
        profile.speed_thresholds, profile.snr_thresholds)
    record[0x8c], record[0x8d] = velocity_index, snr_index
    process = profile.process_variances[velocity_index]
    if record[0xda] != 1:
        covariance = initial_covariance(interval, process)
        struct.pack_into('<8f', record, 0xb0, *(covariance+covariance))
        record[0xda] = 1
    for axis in range(2):
        measurement = profile.single_measurement if source == 1 else profile.measurements[axis][snr_index]
        if source != 1 and record[0x107] == 3 and measurement < profile.separation_floor:
            measurement = profile.separation_floor
        predicted, gains, posterior = update_axis(struct.unpack_from('<4f', record, 0xb0+axis*16),
                                                  interval, process, measurement)
        struct.pack_into('<4f', record, 0x90+axis*16, *predicted)
        struct.pack_into('<f', record, 0x60+axis*4, gains[0])
        struct.pack_into('<f', record, 0x68+axis*4, gains[1])
        struct.pack_into('<4f', record, 0xb0+axis*16, *posterior)
    store.records[index] = bytes(record)
    return velocity_index, snr_index
