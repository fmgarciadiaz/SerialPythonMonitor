"""Freeze explicitly transferred, owned history windows for display cursors."""
from collections.abc import Mapping

import numpy as np


def freeze_owned_x_frame(xs, ys, channels, owned_y=()):
    """Transfer explicitly owned arrays while copying ring-backed Y values."""
    if (not isinstance(xs,np.ndarray) or xs.dtype!=np.float64 or xs.ndim!=1
            or not xs.flags.c_contiguous or not xs.flags.owndata or xs.base is not None
            or not isinstance(ys,Mapping)):
        return None
    channels=tuple(channels)
    if any(c not in ys for c in channels) or any(len(v)!=len(xs) for v in ys.values()):
        return None
    owned_y=set(owned_y)
    if not owned_y.issubset(ys):return None
    for name in owned_y:
        v=ys[name]
        if (not isinstance(v,np.ndarray) or v.dtype!=np.float64 or v.ndim!=1
                or not v.flags.c_contiguous or not v.flags.owndata or v.base is not None):
            return None
    copied={c:(v if c in owned_y else np.array(v,dtype=float,copy=True)) for c,v in ys.items()}
    xs.setflags(write=False)
    for name in owned_y:copied[name].setflags(write=False)
    return xs,copied,channels


def freeze_owned_frame(xs, ys, channels):
    """Return a frozen frame, or None without changing any invalid inputs.

    Call only when the caller explicitly transfers ownership of copied windows.
    Ownership flags alone do not establish permission to freeze an array.
    """
    if not isinstance(ys, Mapping):
        return None
    channels = tuple(channels)
    x = dict(xs) if isinstance(xs, Mapping) else xs
    y = dict(ys)
    if isinstance(x, dict):
        if x.keys() != y.keys():
            return None
        arrays = list(x.values()) + list(y.values())
    else:
        arrays = [x, *y.values()]
    if any(not isinstance(a, np.ndarray) or a.dtype != np.float64
           or a.ndim != 1 or not a.flags.c_contiguous
           or not a.flags.owndata or a.base is not None for a in arrays):
        return None
    if any(c not in y for c in channels):
        return None
    if any(len(x[c] if isinstance(x, dict) else x) != len(values)
           for c, values in y.items()):
        return None
    for array in arrays:
        array.setflags(write=False)
    return x, y, channels
