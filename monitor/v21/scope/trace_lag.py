"""Estimate relative display delay from a short span of acquired samples."""
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import correlate, resample_poly


MAX_RADIO_LAG_SECONDS = 3


def aligned_window(clock, left, right, lag_us, step_us):
    """Include adjacent samples so the curve crosses each view boundary."""
    left, right = left + lag_us, right + lag_us
    a, b = clock.searchsorted(left), clock.searchsorted(right, 'right')
    first, end = a, b
    # Include real neighboring points only. Never bridge a gap in acquisition.
    if 0 < a < len(clock) and clock[a] > left and clock[a] - clock[a-1] <= 1.5 * step_us:
        first -= 1
    if 0 < b < len(clock) and clock[b-1] < right and clock[b] - clock[b-1] <= 1.5 * step_us:
        end += 1
    return first, end, a, b


def estimate_lag(reference, response, max_lag, *, min_score=.55):
    """Return the signed delay in samples, or None for ambiguous signals."""
    reference = reference - reference.mean()
    response = response - response.mean()
    energy = np.linalg.norm(reference) * np.linalg.norm(response)
    if not np.isfinite(energy) or energy < len(reference) * 1e-8:
        return None
    correlation = abs(correlate(response, reference, method='fft'))
    center = len(reference) - 1
    scores = correlation[center-max_lag:center+max_lag+1] / energy
    peak = int(np.argmax(scores))
    if peak in (0, len(scores)-1) or scores[peak] < min_score:
        return None
    # Exclude the peak's shoulders, then compare against other local maxima.
    others = (scores[1:-1] >= scores[:-2]) & (scores[1:-1] >= scores[2:])
    others[max(0, peak-3):peak+2] = False
    if np.any(others) and np.max(scores[1:-1][others]) > .8 * scores[peak]:
        return None
    left, middle, right = scores[peak-1:peak+2]
    curvature = left - 2 * middle + right
    fraction = .5 * (left - right) / curvature if curvature < 0 else 0.
    return peak - max_lag + fraction


def _level_normalized(values, rate):
    """Suppress slow DC and gain changes without boosting silent intervals."""
    if not np.isfinite(values).all():
        return None
    width = max(3, round(rate * .04)) | 1
    centered = values - uniform_filter1d(values, width)
    rms = np.sqrt(np.mean(centered**2))
    if rms < .0001:
        return None
    local_power = uniform_filter1d(centered**2, width)
    return centered / np.sqrt(np.maximum(local_power, (.25 * rms)**2))


def _sample_window(clock, history, rate, grid, step_us):
    stride = max(1, int(rate * step_us / 1e6))
    margin = 12 * stride * 1e6 / rate
    start = clock.searchsorted(grid[0] - margin)
    end = clock.searchsorted(grid[-1] + margin, 'right')
    times = clock.window_view(start, end)
    raw_step = 1e6 / rate
    if len(times) < 2:
        return None
    for offset in range(0, len(times) - 1, 262144):
        if np.any(np.abs(np.diff(times[offset:offset + 262145]) - raw_step) > .5 * raw_step):
            return None
    values = history.window_view(start, end)
    if stride > 1:
        values = resample_poly(values, 1, stride)
        times = times[::stride]
    if grid[0] < times[0] or grid[-1] > times[-1]:
        return None
    return np.interp(grid, times, values)


def _mixed_lag(a, b, rate, max_lag):
    a, b = _level_normalized(a, rate), _level_normalized(b, rate)
    if a is None or b is None:
        return None

    # A click, noisy passage or change in volume can spoil one section.
    # Require agreement between separate sections instead of requiring
    # every section of the capture to have a usable result.
    tolerance = .00075 * rate
    offsets = []
    width = min(len(a), max(len(a) // 3, max_lag + round(.65 * rate)))
    # Shift the windows across the recording while retaining usable overlap
    # at the longest candidate lag. A window used alone needs a stronger peak.
    for start in sorted({0, (len(a) - width) // 2, len(a) - width}):
        window = slice(start, start + width)
        lag = estimate_lag(a[window], b[window], max_lag, min_score=.20)
        if lag is not None:
            offsets.append(lag)
    for lag in offsets:
        agreed = [value for value in offsets if abs(value - lag) <= tolerance]
        if len(agreed) >= 2:
            return float(np.median(agreed))

    # A long, clearly identifiable waveform can provide sufficient evidence
    # on its own, including when one part of the capture is nearly silent.
    return estimate_lag(a, b, max_lag, min_score=.48)


def measure_lag(reference, response, mixed):
    """Read only the recent overlap, independent of the displayed time span."""
    clock_a, values_a, rate_a = reference
    clock_b, values_b, rate_b = response
    if min(rate_a, rate_b) <= 0 or min(len(clock_a), len(clock_b)) < 2:
        return None
    rate = min(rate_a, rate_b, 8000) if mixed else min(rate_a, rate_b)
    step = 1e6 / rate
    end = min(clock_a[-1], clock_b[-1]) - 2 * step
    count, max_lag = 4096, 128
    if mixed:
        available = end - max(clock_a[0], clock_b[0])
        count = min(round(6 * rate), int(available / step) - 12)
        if count < round(.65 * rate):
            return None
        max_lag = min(MAX_RADIO_LAG_SECONDS * int(rate), count * 3 // 5)
    grid = end - np.arange(count-1, -1, -1) * step
    a = _sample_window(clock_a, values_a, rate_a, grid, step)
    b = _sample_window(clock_b, values_b, rate_b, grid, step)
    if a is None or b is None:
        return None
    lag = _mixed_lag(a, b, rate, max_lag) if mixed else estimate_lag(a, b, max_lag)
    return None if lag is None else lag * step
