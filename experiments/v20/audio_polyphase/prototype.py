"""Private building block for rational windowed-sinc audio conversion.

This module is not connected to the live audio pipeline.
"""
import math
import numpy as np
from scipy.signal import upfirdn


class RationalSincKernel:
    """Evaluate precomputed phase weights over a global input/output timeline."""
    def __init__(self, weights, numerator, denominator, radius):
        if (type(numerator) is not int or type(denominator) is not int or
                type(radius) is not int or not 1 <= numerator <= 1024 or
                not 1 <= denominator <= 4096 or radius < 1 or
                math.gcd(numerator, denominator) != 1):
            raise ValueError('Unsupported rational kernel geometry')
        weights = np.asarray(weights, dtype=float)
        if weights.shape != (denominator, 2*radius) or not np.isfinite(weights).all():
            raise ValueError('Invalid phase weights')
        self.numerator, self.denominator, self.radius = numerator, denominator, radius
        delay = radius*denominator
        padding = (-delay) % numerator
        self.delay_outputs = (delay+padding)//numerator
        self.taps = np.pad(weights[:, ::-1].T.ravel(), (padding, 0))

    def process(self, buffer, origin, start, stop):
        if (type(origin) is not int or type(start) is not int or type(stop) is not int or
                origin < 0 or start < 0 or stop < start):
            raise ValueError('Invalid global interval')
        values = np.asarray(buffer, dtype=float)
        if values.ndim != 1:
            raise ValueError('Input must be one-dimensional')
        if start == stop:
            return np.empty(0)
        n, d, radius = self.numerator, self.denominator, self.radius
        first_center = start*n//d
        last_center = (stop-1)*n//d
        if max(0, first_center-radius+1) < origin or last_center+radius >= origin+len(values):
            raise ValueError('Insufficient input history or lookahead')
        padleft = origin % n
        aligned_origin = origin-padleft
        source = np.pad(values, (padleft, 0)) if padleft else values
        output = upfirdn(self.taps, source, up=d, down=n)
        offset = self.delay_outputs-aligned_origin*d//n
        first, last = start+offset, stop+offset
        if first < 0 or last > len(output):
            raise ValueError('Output interval outside convolution')
        return output[first:last]
