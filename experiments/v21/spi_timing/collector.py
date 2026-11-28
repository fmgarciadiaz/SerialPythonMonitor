"""Decode the private V21 timings before accumulating MCU telemetry."""
from experiments.v21.spi_timing.stage import decode
from tools.ack_batch_timing_v19 import AckBatchTiming
from tools.relay_wire_metrics_v19 import WireMetrics
from tools.spi_batch_timing_v19 import add, empty, report


class SplitAckTiming(AckBatchTiming):
    def native(self, epoch, sequence, phase, prepare, check):
        key = (epoch, sequence // 2)
        if not sequence & 1 or self.last == key:
            return
        self.last = key
        paired = next((r for r in reversed(self.replies) if r[0] == sequence // 2), None)
        label, reason = (paired[1], paired[2]) if paired else ('no_wav_ack', 0)
        group_key = (phase, label, reason)
        if group_key not in self.groups and len(self.groups) >= 64:
            self.omitted += 1
            return
        group = self.groups.setdefault(group_key, {})
        for name, value in decode(prepare, check).items():
            if name not in group:
                group[name] = empty()
            add(group[name], value)

    def report(self):
        return dict(groups=[dict(phase=p, ack_command=c, reason=r,
                                 **{name: report(data) for name, data in group.items()})
                            for (p, c, r), group in sorted(self.groups.items())],
                    matched_replies=self.matched, unmatched_replies=self.unmatched,
                    omitted_groups=self.omitted,
                    note='Same-batch ACK correlation with times from the previous iteration.')


class SplitWireMetrics(WireMetrics):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ack_batch_timing = SplitAckTiming()

    def report(self):
        result = super().report()
        result.pop('spi_batch_timing', None)
        result.pop('slowest_node_observations', None)
        result['ordinary_timing_valid'] = False
        result['performance_acceptance_eligible'] = False
        return result


class CrcWireMetrics(WireMetrics):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        original=self.ack_batch_timing.native
        def native(epoch,sequence,phase,prepare,check):
            original(epoch,sequence,phase,check >> 16,check & 65535)
        self.ack_batch_timing.native=native
    def report(self):
        result=super().report()
        result['ordinary_timing_valid']=False
        result['performance_acceptance_eligible']=False
        result['crc_timing_note']='ACK prepare field is CRC microseconds; check field is total check microseconds.'
        return result
