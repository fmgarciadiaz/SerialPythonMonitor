"""Bounded live RADIO audio source for the existing 20/40 kHz A0 DAC stream."""
from collections import deque
from dataclasses import replace
from threading import Lock
import time
import numpy as np
from monitor.v21.receiver.unoq_acquisition import experimental_adc8
from monitor.v21.radio.loop_guard import RadioLoopGuard


def acquisition_error(config):
    # Higher ADC14 rates require exact geometry and combined physical evidence;
    # do not extend a successful profile's permission to neighboring candidates.
    qualified = (getattr(config, '_native', None) or {}).get('combined_qualified', False)
    adc14 = qualified and (config.bits,config.channels,config.period,config.node_pairs) in ((14,1,176,5952),(14,1,170,5952),(14,1,160,5952), (14,1,156,5952))
    if config.bits==14 and config.rate>851063 and not adc14:
        return 'Radio A0: este perfil de 14 bits está pendiente de validación conjunta'
    adc8_high = experimental_adc8(config) or (qualified and (config.bits,config.channels,config.period,config.node_pairs) in ((8,1,88,3488),(8,1,86,3488)))
    if config.rate>1600000 and not adc8_high:return 'Radio A0: tasa de adquisición pendiente de validación conjunta'
    return None

class RadioDacSource:
    live = True
    radio_audio = True
    # Paired V21 PCM12: 22 x 640 samples hold 352 ms at 40 kHz.
    poll_interval = .04
    credit_window = 30
    chunk_interval = .006
    chunk_burst = 2
    rate = 40000
    minimum_blocks = 22
    maximum_blocks = 22
    duration_seconds = 24 * 3600

    def __init__(self, volume=.25, buffer_seconds=.5, input_source='RADIO', rate=40000, input_rate=None):
        if rate not in (20000,40000):raise ValueError('Radio A0 admite 20 o 40 kHz')
        self.rate=rate
        self.input_rate=rate if input_rate is None else input_rate
        if self.input_rate not in (20000,40000,48000):raise ValueError("FS audio RADIO no soportada")
        self._resampler=None
        # Slight refill surplus without the former eight-block startup burst.
        self.chunk_interval=.9*640/rate
        if input_source not in ('RADIO','FILTER'):raise ValueError('Entrada Radio A0 inválida')
        self.input_source=input_source
        if not 0 <= volume <= 1:raise ValueError('Volumen Radio fuera de rango')
        if not 0 <= buffer_seconds <= .6:raise ValueError('Reserva Radio fuera de rango')
        self.prebuffer_samples = int(buffer_seconds*self.rate)
        self.buffer_minimum = None
        self.target_blocks = 12 if rate == 20000 else self.minimum_blocks
        self._lock = Lock()
        self._chunks = deque()
        self._available = 0
        self._position = 0
        self._key = None
        self._volume = self._previous_volume = float(volume)
        self._fade_in_end=0;self._fade_out_start=None;self._fade_out_end=None
        self._last_signal=0.;self._retune_transition=None
        self.closed = False
        self.error = None
        self.clipped_samples = 0
        self.retunes = 0
        self.transition_silence_samples = 0
        self.played = 0
        self.accepted = 0
        self.loop_guard = RadioLoopGuard(rate)
        self._started_at=time.monotonic()
        self._feed_at=self._chunk_at=None
        self._delivery_events=deque(maxlen=64)
        self._delivery_stats={'feed_gap_max_ms':0.,'chunk_gap_max_ms':0.,'audio_waits':0}
        self._transport_max_ms={}

    def _delivery_event(self,kind,now,**details):
        # Called under the source lock; only exceptional gaps enter the ring.
        self._delivery_events.append(dict(kind=kind,seconds=now-self._started_at,
            buffered_samples=self._available,rendered=self._position,
            played=self.played,accepted=self.accepted,**details))

    def observe_transport(self,stage,seconds):
        with self._lock:
            ms=float(seconds)*1000
            self._transport_max_ms[stage]=max(self._transport_max_ms.get(stage,0.),ms)
            if seconds>=.02:
                self._delivery_event(stage,time.monotonic(),duration_ms=ms)

    def observe_transport_snapshot(self,snapshot):
        with self._lock:self._pcm_transport_snapshot=dict(snapshot)

    def observe_input(self, values, rate):
        with self._lock:
            if self.closed or self.error:return
        # The single DSP owner may compute correlation while the transport
        # consumes buffered audio. The guard protects its output snapshot itself.
        began=time.monotonic()
        detected=self.loop_guard.observe(values,rate)
        observed_ms=(time.monotonic()-began)*1000
        with self._lock:
            if self.closed or self.error:return
            self._transport_max_ms['loop_observe']=max(self._transport_max_ms.get('loop_observe',0.),observed_ms)
            if observed_ms>=20:self._delivery_event('loop_observe',time.monotonic(),duration_ms=observed_ms)
            if detected:
                self.error='Radio A0: posible realimentación A0 → CH1; salida detenida'
                self._chunks.clear();self._available=0

    def __len__(self):return self.rate * self.duration_seconds

    def set_volume(self, value):
        if not 0 <= value <= 1:raise ValueError('Volumen Radio fuera de rango')
        with self._lock:self._volume = float(value)

    def observe_status(self, status):
        with self._lock:
            self.played = int(status.played)
            self.accepted = int(status.accepted)
            if int(getattr(status,'state',-1))==4:
                self._delivery_event('dac_underrun',time.monotonic(),
                    remaining_samples=self.accepted-self.played)

    def record_transport_underrun(self, transport, observed_at):
        with self._lock:
            self.transport_underrun=dict(transport,child_observed_at=observed_at,
                parent_observed_at=time.monotonic(),parent_buffered_samples=self._available)

    def feed_transition_silence(self,count):
        """Keep the duration of intentionally discarded old-tuning audio."""
        with self._lock:
            if self.closed or self.error or self._key is None or count<=0:return
            count=round(count*self.rate/self.input_rate)
            if self._available+count>self.rate:
                self.error='Radio A0 atrasada: buffer de audio completo'
                self._chunks.clear();self._available=0;return
            reserve=self._available+count
            self._chunks.clear();self._chunks.append(np.zeros(reserve));self._available=reserve
            if self._position:self._retune_transition=(self._position,reserve,self._last_signal)
            self.transition_silence_samples+=count

    def feed_result(self, result):
        settings=result['settings']
        config=getattr(settings,'acquisition',None)
        if config is not None:
            error=acquisition_error(config)
            if error:
                with self._lock:
                    self.error=error;self._chunks.clear();self._available=0
                return
        audio = result.get('audio');key = result.get('radio_key')
        offset=settings.radio_offset
        if self.input_source=='FILTER':
            if settings.filter.source!='RADIO':
                with self._lock:self.error='Radio A0: seleccionar RADIO como fuente de FILTER'
                return
            audio=result.get('audio_filter')
            if audio is None or not len(audio):return
            offset=result.get('audio_filter_offset')
            if offset is None:
                with self._lock:self.error='Radio A0: FILTER sin referencia de nivel'
                return
            if key is not None:
                filter_config = settings.filter
                if filter_config.mode == 'equalizer':
                    # A gain edit is continuous; retain already queued audio.
                    filter_config = replace(filter_config, eq_gains=())
                key = (*key, filter_config)
        if audio is None or key is None:return
        values = np.asarray(audio, dtype=float) - offset
        with self._lock:
            if self.closed or self.error:return
            if key[2] != self.input_rate:
                self.error = f'Radio A0 requiere FS SALIDA de RADIO a {self.input_rate//1000} kHz';return
            if self._key != key:
                if self._key is not None:self.retunes += 1
                # Retuning discards old station audio, preserving the time reserve
                # with neutral output while the new DSP generation catches up.
                reserve=self._available if self._key is not None else 0
                if self._key is not None and self._position:
                    self._retune_transition=(self._position,reserve,self._last_signal)
                self._chunks.clear()
                if reserve:self._chunks.append(np.zeros(reserve))
                self._key = key
                if self.input_rate!=self.rate:
                    from monitor.v21.radio.stream import AudioResampler
                    self._resampler=AudioResampler(self.input_rate,self.rate)
            if not np.isfinite(values).all():
                self.error = 'Radio A0: audio inválido';return
            if self._resampler is not None:values=self._resampler.process(values)
            if self._available + len(values) > self.rate:
                self.error = 'Radio A0 atrasada: buffer de audio completo'
                self._chunks.clear();self._available = 0;return
            if len(values):
                now=time.monotonic()
                if self._feed_at is not None:
                    gap=now-self._feed_at
                    self._delivery_stats['feed_gap_max_ms']=max(self._delivery_stats['feed_gap_max_ms'],gap*1000)
                    if gap>=.05:self._delivery_event('dsp_feed_gap',now,duration_ms=gap*1000)
                self._feed_at=now
                self._chunks.append(values);self._available += len(values)

    def fade_in(self,seconds=.02):
        with self._lock:self._fade_in_end=max(1,round(self.rate*seconds))

    def fade_out(self,seconds=.02):
        with self._lock:
            self._fade_out_start=self._position
            self._fade_out_end=self._position+max(1,round(self.rate*seconds))
            return self._fade_out_end

    def try_codes(self, start, end, levels=None):
        # This source has its own volume. WAV/Synth amplitude must not scale it.
        began=time.monotonic()
        with self._lock:
            waited_ms=(time.monotonic()-began)*1000
            self._transport_max_ms['source_lock_wait']=max(self._transport_max_ms.get('source_lock_wait',0.),waited_ms)
            if waited_ms>=20:self._delivery_event('source_lock_wait',time.monotonic(),duration_ms=waited_ms)
            if self.closed or self.error:return None
            if self._available < end-start:
                if self._position:self._delivery_stats['audio_waits']+=1
                return None
            if start != self._position:raise ValueError('Posición Radio A0 discontinua')
            count = end-start
            if not self._position and self._available < max(count,self.prebuffer_samples):return None
            parts=[];left=count
            while left:
                chunk=self._chunks.popleft();take=min(left,len(chunk))
                parts.append(chunk[:take]);left-=take
                if take<len(chunk):self._chunks.appendleft(chunk[take:])
            now=time.monotonic()
            if self._chunk_at is not None:
                gap=now-self._chunk_at
                self._delivery_stats['chunk_gap_max_ms']=max(self._delivery_stats['chunk_gap_max_ms'],gap*1000)
                if gap>=.05:self._delivery_event('chunk_gap',now,duration_ms=gap*1000)
            self._chunk_at=now
            self._available-=count;self._position=end
            self.buffer_minimum=self._available if self.buffer_minimum is None else min(self.buffer_minimum,self._available)
            volume=(self._volume if self._previous_volume==self._volume else
                    np.linspace(self._previous_volume,self._volume,count))
            signal=np.concatenate(parts)*volume
            indices=np.arange(start,end) if self._fade_in_end or self._fade_out_end is not None or self._retune_transition is not None else None
            if self._retune_transition is not None:
                began,reserve,previous=self._retune_transition
                fade_out=max(2,round(self.rate*.005));fade_in=max(2,round(self.rate*.02))
                if reserve>=fade_out:
                    split=began+reserve;old=indices<split
                    signal[old]=previous*np.clip(1-(indices[old]-began)/(fade_out-1),0,1)
                    signal[~old]*=np.clip((indices[~old]-split)/(fade_in-1),0,1)
                    finished=split+fade_in
                else:
                    # With little/no reserve, crossfade directly from the last
                    # emitted DAC level instead of inserting an abrupt zero.
                    mix=np.clip((indices-began)/(fade_in-1),0,1)
                    signal=previous*(1-mix)+signal*mix
                    finished=began+fade_in
                if end>=finished:self._retune_transition=None
            if self._fade_in_end:
                signal*=np.clip(indices/self._fade_in_end,0,1)
                if end>=self._fade_in_end:self._fade_in_end=0
            if self._fade_out_end is not None:
                signal*=np.clip((self._fade_out_end-1-indices)/max(1,self._fade_out_end-1-self._fade_out_start),0,1)
            signal+=1.65
            self._previous_volume=self._volume
            self.clipped_samples+=int(np.count_nonzero((signal<0)|(signal>3.3)))
            codes=np.rint(np.clip(signal,0,3.3)*(4095/3.3)).astype('<u2')
            self._last_signal=float(codes[-1])*3.3/4095-1.65
            self.loop_guard.sent(codes,start)
            return codes

    def render_dac_codes(self,start,end,amplitude,offset):
        return self.try_codes(start,end,(amplitude,offset))

    def diagnostics(self):
        with self._lock:
            now=time.monotonic()
            return dict(input_source=self.input_source,rate=self.rate,played=self.played,accepted=self.accepted,
                        chunk_interval=self.chunk_interval,chunk_burst=self.chunk_burst,
                        target_blocks=self.target_blocks,
                        pcm_transport=getattr(self,'_pcm_transport_snapshot',None),
                        transport_underrun=getattr(self,"transport_underrun",None),
                        delivery=dict(self._delivery_stats,transport_max_ms=dict(self._transport_max_ms),
                            feed_age_ms=(now-self._feed_at)*1000 if self._feed_at is not None else None,
                            chunk_age_ms=(now-self._chunk_at)*1000 if self._chunk_at is not None else None,
                            events=list(self._delivery_events)),
                        buffered_samples=self._available,buffer_minimum=self.buffer_minimum,
                        retunes=self.retunes,error=self.error,closed=self.closed,
                        transition_silence_samples=self.transition_silence_samples,
                        loop_score=self.loop_guard.score,loop_hits=self.loop_guard.hits)

    def close(self):
        with self._lock:
            self.closed=True;self._chunks.clear();self._available=0


class HighRateRadioDacSource(RadioDacSource):
    """Qualified ADC14/851063 path; other formats retain their refill policy."""
    chunk_burst=2

    def observe_input(self, values, rate):
        # The single DSP owner runs correlation outside the audio buffer lock.
        with self._lock:
            if self.closed or self.error:return
        detected=self.loop_guard.observe(values,rate)
        with self._lock:
            if self.closed or self.error:return
            if detected:
                self.error='Radio A0: posible realimentación A0 → CH1; salida detenida'
                self._chunks.clear();self._available=0

