"""Incremental summaries of fixed, absolute sample blocks for V(t) display.

This module owns only summaries. Full samples remain in the acquisition history.
"""
from collections import deque
from itertools import islice
import numpy as np


def worth_caching(samples,rate,*,running,temporal,channels,detail,style,gpu,trigger,audio=False):
    """Restrict the cache to long, dense single-channel roll."""
    return (running and temporal and channels==('CH1',) and detail==100
            and style=='Rápido' and gpu and not trigger and not audio and rate>0
            and samples>=2*rate)


def windows_overlap(previous,current,minimum=.75):
    if previous is None:return False
    start,end=current;old_start,old_end=previous
    if end<=start:return False
    return max(0,min(end,old_end)-max(start,old_start))/(end-start)>=minimum


class IncrementalExtrema:
    """Retain first, last, minimum and maximum for completed fixed-size blocks.

    Indices are absolute and extrema retain their original sample positions.
    Non-finite blocks are marked invalid so a caller can use the full path.
    """
    _RADIX = 4

    def __init__(self, block_size=256, max_blocks=65536):
        if block_size < 2 or max_blocks < 1:
            raise ValueError('Invalid incremental cache size')
        self.block_size=int(block_size)
        self.blocks=deque(maxlen=int(max_blocks))
        self._levels=[self.blocks]+[deque(maxlen=int(max_blocks)) for _ in range(3)]
        self._level_pending=[[] for _ in range(3)]
        self._pending=np.empty(0,dtype=float)
        self.next_index=None

    def clear(self):
        for level in self._levels:level.clear()
        for pending in self._level_pending:pending.clear()
        self._pending=np.empty(0,dtype=float)
        self.next_index=None

    def append(self, start, values):
        data=np.asarray(values,dtype=float)
        if data.ndim!=1:raise ValueError('Expected one-dimensional samples')
        start=int(start)
        if self.next_index is not None and start!=self.next_index:
            self.clear()
        if self.next_index is None:self.next_index=start
        if not len(data):return
        self.next_index=start+len(data)
        if len(self._pending):
            data=np.concatenate((self._pending,data))
        first=self.next_index-len(data)
        count=len(data)//self.block_size
        if count:
            matrix=data[:count*self.block_size].reshape(count,self.block_size)
            finite=np.isfinite(matrix).all(axis=1)
            safe=np.where(np.isfinite(matrix),matrix,0.) if not finite.all() else matrix
            lows=safe.argmin(axis=1);highs=safe.argmax(axis=1)
            for i in range(count):
                row=matrix[i];base=first+i*self.block_size
                self._push((base,base+self.block_size,bool(finite[i]),
                    (base,float(row[0])),(base+int(lows[i]),float(row[lows[i]])),
                    (base+int(highs[i]),float(row[highs[i]])),
                    (base+self.block_size-1,float(row[-1]))))
        self._pending=data[count*self.block_size:].copy()

    def _push(self, block):
        self.blocks.append(block)
        for level,pending in enumerate(self._level_pending):
            pending.append(block)
            if len(pending) < self._RADIX: return
            valid=all(b[2] for b in pending)
            low=min(pending,key=lambda b:(b[4][1],b[4][0]))[4]
            high=max(pending,key=lambda b:(b[5][1],-b[5][0]))[5]
            block=(pending[0][0],pending[-1][1],valid,pending[0][3],low,high,pending[-1][6])
            self._levels[level+1].append(block)
            pending.clear()

    def completed(self, start, end):
        """Yield complete overlapping blocks; callers handle partial edges."""
        return tuple(block for block in self.blocks if block[0]>=start and block[1]<=end)

    def display_indices(self, start, values, pixels):
        """Return original sample indices for a window, or None for fallback.

        Whole cached blocks are divided among the display buckets. Partial
        edge blocks are inspected directly. Invalid or missing summaries
        must use the existing full-fidelity rendering path.
        """
        values = np.asarray(values)
        if values.ndim != 1:
            return None
        return self._display_indices(start, len(values), pixels, lambda a, b: values[a:b])

    def display_history_indices(self, absolute_start, history, start, end, pixels):
        """Reduce a ring window, reading raw samples only at its two edges."""
        return self._display_indices(absolute_start, end - start, pixels,
                                     lambda a, b: history.window_view(start + a, start + b))

    def _display_indices(self, start, count, pixels, read_edge):
        if pixels < 1 or count < self.block_size * pixels:
            return None
        start = int(start)
        end = start + count
        level=0
        while level+1<len(self._levels) and self.block_size * self._RADIX**(level+1)<=count//pixels:
            level+=1
        block_size=self.block_size * self._RADIX**level
        level_blocks = self._levels[level]
        if not level_blocks:
            return None
        # Completed blocks at each level are contiguous until the cache resets.
        # Select the visible range by block number instead of scanning the deque.
        level_start = level_blocks[0][0]
        first = max(0, (start - level_start + block_size - 1) // block_size)
        stop = min(len(level_blocks), (end - level_start) // block_size)
        if stop <= first:
            return None
        left = level_start + first * block_size - start
        right = level_start + stop * block_size - start
        # Larger uncovered spans indicate stale or evicted summaries.
        if left >= block_size or count - right >= block_size:
            return None
        blocks = tuple(islice(level_blocks, first, stop))
        if any(not block[2] for block in blocks):
            return None
        first_edge = read_edge(0, left)
        last_edge = read_edge(right, count)
        if not np.isfinite(first_edge).all() or not np.isfinite(last_edge).all():return None
        group_count = min(pixels, len(blocks))
        selected=[]
        def edge(part,offset):
            if len(part):
                selected.extend((offset,offset+len(part)-1,
                                 offset+int(part.argmin()),offset+int(part.argmax())))
        edge(first_edge,0)
        # Reduce all screen buckets in NumPy. The input here is the cached
        # block summaries, so even multi-second windows avoid Python loops
        # over individual display buckets and reads of historical samples.
        dtype = np.dtype([('low', float), ('high', float),
                          ('first', np.intp), ('last', np.intp),
                          ('min_index', np.intp), ('max_index', np.intp)])
        summary = np.fromiter(((block[4][1], block[5][1], block[0], block[1] - 1,
                                block[4][0], block[5][0]) for block in blocks),
                              dtype=dtype, count=len(blocks))
        boundaries = np.arange(group_count + 1, dtype=np.intp) * len(blocks) // group_count
        starts, ends = boundaries[:-1], boundaries[1:]
        counts = ends - starts
        low, high = summary['low'], summary['high']
        minimum = np.repeat(np.minimum.reduceat(low, starts), counts)
        maximum = np.repeat(np.maximum.reduceat(high, starts), counts)
        min_indices = np.minimum.reduceat(np.where(low == minimum, summary['min_index'], end), starts)
        max_indices = np.minimum.reduceat(np.where(high == maximum, summary['max_index'], end), starts)
        middle = np.concatenate((summary['first'][starts], min_indices,
                                 max_indices, summary['last'][ends - 1])) - start
        edge(last_edge,right)
        return np.unique(np.concatenate((np.asarray(selected, dtype=np.intp), middle)))
