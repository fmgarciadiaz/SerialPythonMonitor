"""Incremental summaries of fixed, absolute sample blocks for V(t) display.

This module owns only summaries. Full samples remain in the acquisition history.
"""
from collections import deque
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
            if len(pending)<16:return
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

        Whole cached blocks are combined in groups no wider than a screen
        bucket. Partial edge blocks are inspected directly. Invalid or missing
        summaries must use the existing full-fidelity rendering path.
        """
        values=np.asarray(values)
        if values.ndim!=1 or pixels<1 or len(values)<self.block_size*pixels:return None
        start=int(start);end=start+len(values)
        level=0
        while level+1<len(self._levels) and self.block_size*16**(level+1)<=len(values)//pixels:
            level+=1
        block_size=self.block_size*16**level
        blocks=tuple(b for b in self._levels[level] if b[0]>=start and b[1]<=end)
        if not blocks or any(not b[2] for b in blocks):return None
        if any(left[1]!=right[0] for left,right in zip(blocks,blocks[1:])):return None
        left=blocks[0][0]-start;right=blocks[-1][1]-start
        # Only incomplete blocks may be read directly. Larger uncovered spans
        # indicate stale/evicted summaries and must never silently disappear.
        if left>=block_size or len(values)-right>=block_size:return None
        first_edge=values[:left];last_edge=values[right:]
        if not np.isfinite(first_edge).all() or not np.isfinite(last_edge).all():return None
        group=max(1,(len(values)//pixels)//block_size)
        selected=[]
        def edge(part,offset):
            if len(part):
                selected.extend((offset,offset+len(part)-1,
                                 offset+int(part.argmin()),offset+int(part.argmax())))
        edge(first_edge,0)
        for i in range(0,len(blocks),group):
            chunk=blocks[i:i+group]
            low=min(chunk,key=lambda b:(b[4][1],b[4][0]))[4][0]
            high=max(chunk,key=lambda b:(b[5][1],-b[5][0]))[5][0]
            selected.extend((chunk[0][3][0]-start,low-start,high-start,chunk[-1][6][0]-start))
        edge(last_edge,right)
        return np.unique(np.asarray(selected,dtype=np.intp))
