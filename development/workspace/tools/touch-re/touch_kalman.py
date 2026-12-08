"""Independent finite-domain Kalman covariance/gain and index updates.

Caller supplies noise tables and prior covariance. Initialization and prediction
routing are separate boundaries; no private tuning values are embedded here.
"""
from touch_geometry import f32
from touch_track_filters import distance_bucket


def velocity_bucket(counter, first, second, speed, period, half_period):
    return distance_bucket(counter, first, second, speed, period, half_period)


def select_indexes(speed, snr, source, speed_thresholds, snr_thresholds):
    if len(speed_thresholds) != 10 or len(snr_thresholds) != 10:
        raise ValueError('Expected ten thresholds per table')
    velocity = next((i for i, v in enumerate(speed_thresholds) if speed <= v), 9)
    noise = next((i for i, v in enumerate(snr_thresholds) if snr <= v), 9) if source == 0 else 9
    return velocity, noise


def update_axis(prior, interval, process_variance, measurement_variance):
    """Return predicted covariance, gains, and posterior covariance in row order."""
    a, b, c, d = prior
    dt2 = f32(interval*interval)
    q = f32(float(process_variance))
    p00 = f32(f32(f32(dt2*d)+f32(a+f32(f32(c+b)*interval)))+
              f32(f32(f32(dt2*dt2)*.25)*q))
    cross = f32(f32(f32(dt2*interval)*.5)*q)
    p10 = f32(f32(c+f32(d*interval))+cross)
    p01 = f32(f32(b+f32(d*interval))+cross)
    p11 = f32(d+f32(dt2*q))
    denominator = f32(p00+measurement_variance)
    if denominator == 0:
        raise ValueError('Kalman innovation variance must be nonzero')
    position_gain = f32(p00/denominator)
    velocity_gain = f32(p10/f32(measurement_variance+p00))
    complement = f32(1.-position_gain)
    posterior = (f32(complement*p00), f32(complement*p01),
                 f32(p10-f32(p00*velocity_gain)), f32(p11-f32(p01*velocity_gain)))
    return (p00, p01, p10, p11), (position_gain, velocity_gain), posterior
