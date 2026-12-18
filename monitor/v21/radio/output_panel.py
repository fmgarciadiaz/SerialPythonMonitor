"""Generator Radio: shared RADIO tuning/audio, independent A0 volume."""
import queue
import json,logging
import math,time
import numpy as np
from PySide6 import QtCore,QtWidgets
from monitor.v21.paths import diagnostics_dir
from monitor.v21.ui.qt_assets import add_source_items
from monitor.v21.radio.output import RadioDacSource,HighRateRadioDacSource,acquisition_error
from monitor.v21.radio.am import radio_input_supported,radio_tuning_max
from monitor.v21.radio.tuning import tuning_bounds,alias_frequency

def radio_poll_interval(source,config,input_rate,input_source):
    from monitor.v21.receiver.unoq_acquisition import experimental_adc8, extreme_adc8
    if input_rate == 20000 and input_source == 'RADIO' and extreme_adc8(config):
        # The 20 kHz queue has enough reserve to refresh status less often.
        # Leave the pacing and credits for actual PCM blocks intact.
        return .08
    if experimental_adc8(config) and input_rate==40000 and input_source=='RADIO':
        # At 72 ticks, 80 ms underruns A0; 40 ms passed the 120 s combined trial.
        # Keep the previously tested slower query cadence for other profiles.
        if config.rate==2222222:return .04
        return .08
    return source.poll_interval

def record_stop(owner,source,reason,status=None):
    """Keep the cause across UI resets without blocking acquisition or hiding faults."""
    from datetime import datetime
    try:
        config=owner.applied_configuration
        entry=dict(time=datetime.now().astimezone().isoformat(),reason=reason,
                   adc=dict(bits=config.bits,rate=config.rate),source=source.diagnostics())
        if status is not None:
            entry['dac']={name:int(getattr(status,name)) for name in
                          ('state','reason','played','accepted','free_blocks','queue_slots')
                          if hasattr(status,name)}
        path=diagnostics_dir() / 'radio_a0_stops.jsonl'
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('a',encoding='utf-8') as stream:stream.write(json.dumps(entry,ensure_ascii=False)+'\n')
    except (OSError,AttributeError,TypeError,ValueError):
        logging.getLogger(__name__).exception('No se pudo guardar la causa de Stop RADIO A0')

class RadioOutputPanel(QtWidgets.QWidget):
    def __init__(self,owner,dial_type=QtWidgets.QDial,combo_type=QtWidgets.QComboBox):
        super().__init__();self.owner=owner;self.source=None
        box=QtWidgets.QVBoxLayout(self);box.setContentsMargins(0,6,0,0);box.setSpacing(6)
        self.frequency=QtWidgets.QLabel('Sintonía del panel RADIO')
        self.frequency.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.frequency)
        self.input_source=combo_type()
        add_source_items(self.input_source, ('RADIO', 'FILTER'))
        self.input_source.setProperty('centerInWholeBox',True)
        self.input_source.setToolTip('IN: RADIO demodulada o FILTER con fuente RADIO')
        self.input_source.currentTextChanged.connect(self.input_changed)
        self.play=QtWidgets.QPushButton('▶ Play');self.play.clicked.connect(self.toggle)
        box.addWidget(self.play)
        levels=QtWidgets.QHBoxLayout();levels.setSpacing(6)
        volume_box=QtWidgets.QVBoxLayout();offset_box=QtWidgets.QVBoxLayout()
        label=QtWidgets.QLabel('Volumen · A0');label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter);volume_box.addWidget(label)
        self.volume=dial_type();self.volume.setRange(0,100);self.volume.setValue(60)
        self.volume.setFixedSize(64,64);self.volume.setNotchesVisible(True)
        self.volume.setProperty('amplitudeColor',True)
        self.volume.audio_meter_level=0.
        self._meter_peak=0.;self._meter_at=0.;self._meter_level=0.
        self._meter_audio_at=0.
        self._meter_raw_peak=0.;self._meter_last_seen_at=0.
        volume_box.addWidget(self.volume,0,QtCore.Qt.AlignmentFlag.AlignCenter)
        self.value=QtWidgets.QLabel('60 %');self.value.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter);volume_box.addWidget(self.value)
        offset_label=QtWidgets.QLabel('Offset');offset_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        offset_box.addWidget(offset_label)
        self.offset_box=offset_box
        levels.addLayout(volume_box,1);levels.addLayout(offset_box,1);box.addLayout(levels)
        self.volume.valueChanged.connect(self.volume_changed)
        from monitor.v21.radio.led_spectrum import RadioLedSpectrum
        self.audio_spectrum=RadioLedSpectrum(self);box.addWidget(self.audio_spectrum)
        self.state=QtWidgets.QLabel('Audio de RADIO → A0 · 20/40 kHz');self.state.setWordWrap(True);box.addWidget(self.state)
        self.state.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.timer=QtCore.QTimer(self);self.timer.setInterval(200);self.timer.timeout.connect(self.sync)
        self.animation_timer=QtCore.QTimer(self)
        self.animation_timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.animation_timer.setInterval(34)
        self.animation_timer.timeout.connect(self._animate_meter)

    def _sync_animation(self):
        if self.isVisible() and self.owner.radio_enabled.isChecked():
            if not self.animation_timer.isActive():self.animation_timer.start()
        else:
            self.animation_timer.stop()
            self._meter_peak=self._meter_level=0.;self._meter_target=0.
            self._meter_raw_peak=0.;self._meter_last_seen_at=0.
            self.volume.audio_meter_level=0.;self.volume.update()
            self.audio_spectrum.levels[:]=0;self.audio_spectrum._target[:]=0
            self.audio_spectrum.update()

    def showEvent(self,event):
        super().showEvent(event);self._sync_animation()

    def hideEvent(self,event):
        self.animation_timer.stop();super().hideEvent(event)

    def _animate_meter(self):
        if not self.owner.radio_enabled.isChecked():self._sync_animation();return
        if self.isVisible() and not self.window().isMinimized():
            self.refresh_meter(time.monotonic())

    def volume_changed(self,value):
        self.value.setText(f'{value} %')
        if self.source is not None:self.source.set_volume(value/100)
        self._refresh_generator_status()

    def observe_audio(self,result):
        """Feed the visual meters from the selected audio, independently of A0."""
        filtered=self.input_source.currentText()=='FILTER'
        audio=result.get('audio_filter' if filtered else 'audio')
        if audio is None or not len(audio):return
        settings=result['settings']
        offset=result.get('audio_filter_offset',0.) if filtered else settings.radio_offset
        if offset is None or not math.isfinite(offset):return
        if self.isVisible():
            if not self.animation_timer.isActive():
                self._sync_animation()
            filter_key = getattr(settings, 'filter', None) if filtered else None
            self.audio_spectrum.feed(audio, (result.get('radio_key'), filtered, filter_key),
                                     settings.audio_rate, offset)
        # At most 256 audio samples per batch; this is a visual meter, not clip detection.
        values=np.asarray(audio)[::max(1,math.ceil(len(audio)/256))]
        peak=float(np.max(np.abs(values-offset)))
        if math.isfinite(peak):
            self._meter_peak=max(self._meter_peak,peak)
            self._meter_audio_at=time.monotonic()

    def refresh_meter(self,now):
        live=self.owner.radio_enabled.isChecked() and now-self._meter_audio_at<.3
        if self.isVisible():self.audio_spectrum.refresh(now,live,self.volume.value()/100)
        if now-self._meter_at>=.075:
            elapsed=now-self._meter_at
            self._meter_at=now if elapsed>=.15 else self._meter_at+.075
            if self._meter_audio_at!=self._meter_last_seen_at:
                self._meter_raw_peak=self._meter_peak;self._meter_peak=0.
                self._meter_last_seen_at=self._meter_audio_at
            self._meter_target=min(1.,self._meter_raw_peak*(self.volume.value()/100)/1.15) if live else 0.
        previous=getattr(self,'_meter_visual_at',None)
        if previous is not None and now-previous<1/30:return
        elapsed=1/30 if previous is None else min(1.,now-previous)
        self._meter_visual_at=now
        target=getattr(self,'_meter_target',0.) if live and self.volume.value() else 0.
        tau=.045 if target>self._meter_level else .18
        self._meter_level+=(target-self._meter_level)*(1-math.exp(-elapsed/tau))
        level=round(self._meter_level*100)/100
        if self.volume.audio_meter_level!=level:
            self.volume.audio_meter_level=level
            self.volume.update()

    def sync(self):
        owner=self.owner
        input_name=self.input_source.currentText()
        tuning = f'{owner.radio_frequency.value():.1f}'.replace('.', ',')
        self.frequency.setText(f'{input_name} · {tuning} kHz → A0')
        if self.source is not None and self.source.error:
            error=self.source.error;self.stop(reason=error);self.state.setText(error)
        elif self.source is not None and not self.source.played:
            self.state.setText('Preparando audio de RADIO…')
        elif self.source is not None:
            self.state.setText(f'RADIO {self.source.input_rate//1000} → A0 {self.source.rate//1000} kHz · '+('recorte' if self.source.clipped_samples else 'en vivo'))
        self._refresh_generator_status()

    def _refresh_generator_status(self):
        if getattr(self.owner,'_central_status_ready',False):self.owner._refresh_status_boxes()

    def radio_changed(self):
        self._sync_animation()
        if self.source is None:
            enabled=self.owner.radio_enabled.isChecked()
            rate=self.owner.radio_output_rate.currentData()
            self.state.setText(f'RADIO {"encendida" if enabled else "apagada"} · {rate/1000:g} kHz · A0 detenido')
        error=acquisition_error(self.owner.applied_configuration)
        if self.source is not None and error:
            self.stop(reason=error);self.state.setText(error);return
        if self.source is not None and self.source.input_source=='FILTER' and self.owner.filter_config.source!='RADIO':
            self.stop(reason='FILTER ya no tiene fuente RADIO')
            self.state.setText('Seleccionar RADIO como fuente de FILTER');return
        if self.source is not None and (not self.owner.radio_enabled.isChecked() or self.owner.radio_output_rate.currentData()!=self.source.input_rate):
            self.stop(reason='RADIO apagada o cambio de FS SALIDA')
        self.sync()

    def input_changed(self,*args):
        if self.source is not None:self.stop(reason='Cambio de entrada IN')
        self.radio_changed()

    def toggle(self):
        owner=self.owner
        if self.source is not None:self.stop();return
        if owner.serial_worker is None or not owner._wav_capable:
            self.state.setText('Conectar Q para enviar RADIO a A0');return
        if owner.output_pending or owner._auto_apply_timer.isActive() or owner._wav_active or owner._wav_preparing or owner.spectral.bode.active:
            self.state.setText('Esperar que la salida esté libre');return
        if not radio_input_supported(owner.applied_configuration):
            self.state.setText('RADIO requiere adquisición de al menos 20 kHz');return
        error=acquisition_error(owner.applied_configuration)
        if error:
            self.state.setText(error);return
        if not tuning_bounds(owner.applied_configuration.actual_rate,owner.radio_bandwidth.currentData(),owner.radio_us.isChecked())[0]<=owner.radio_frequency.value()*1000<=tuning_bounds(owner.applied_configuration.actual_rate,owner.radio_bandwidth.currentData(),owner.radio_us.isChecked())[1]:
            self.state.setText('Sintonía fuera de banda');return
        try:alias_frequency(owner.applied_configuration.actual_rate,owner.radio_frequency.value()*1000,owner.radio_bandwidth.currentData(),owner.radio_us.isChecked())
        except ValueError as exc:
            self.state.setText(str(exc));return
        rate=owner.radio_output_rate.currentData()
        from monitor.v21.receiver.unoq_acquisition import extreme_adc8
        if extreme_adc8(owner.applied_configuration) and rate!=20000:
            self.state.setText('A 2,50 MHz, seleccioná salida RADIO de 20 kHz.');return
        dac_rate=40000 if rate==48000 else rate
        item=owner.wav_rate.findData(dac_rate)
        if item<0 or not owner.wav_rate.model().item(item).isEnabled():
            self.state.setText(f'Q no confirmó salida de audio a {dac_rate//1000} kHz');return
        if self.input_source.currentText()=='FILTER' and owner.filter_config.source!='RADIO':
            self.state.setText('Seleccionar RADIO como fuente de FILTER');return
        source_type=HighRateRadioDacSource if owner.applied_configuration.bits==14 and owner.applied_configuration.rate==851063 else RadioDacSource
        source=source_type(self.volume.value()/100,input_source=self.input_source.currentText(),rate=dac_rate,input_rate=rate)
        if extreme_adc8(owner.applied_configuration) and rate == 20000 and source.input_source == 'RADIO':
            # 16 PCM12 blocks at 20 kHz give the DAC room for delayed refills.
            source.target_blocks = 16
        # Exact combined trial: 127 s ADC8/2M + DAC40k passed with fewer
        # redundant QUERY frames. Keep other profiles at their existing cadence.
        source.poll_interval=radio_poll_interval(source,owner.applied_configuration,rate,self.input_source.currentText())
        if getattr(self,'scan_fade_in',False):
            source.fade_in();self.scan_fade_in=False
        try:
            owner.radio_enabled.setChecked(True)
            owner.serial_worker.set_radio_output_source(source)
            owner.serial_worker.request_wav(1,source,source.rate)
        except queue.Full:
            owner.serial_worker.set_radio_output_source(None);source.close()
            self.state.setText('Salida ocupada; intentar otra vez');return
        self.source=source;owner._wav_active=True;owner._wav_cancelled=False
        self.play.setText('■ Stop');owner._sync_wav_transport();self.timer.start();self.sync()

    def stop(self,reason='Stop solicitado',status=None):
        if self.source is not None:
            record_stop(self.owner,self.source,reason,status)
            self.source.close();self.source=None
            worker=self.owner.serial_worker
            if worker is not None:worker.set_radio_output_source(None)
            self.owner._stop_wav()
        self.timer.stop();self.play.setText('▶ Play');self.state.setText('Audio de RADIO → A0 · 20/40 kHz')
        self._refresh_generator_status()

    def status(self,status):
        if self.source is not None and (int(status.state) in (0,3,4,5) or status.reason):
            message='Radio A0 detenida' if not status.reason and int(status.state) in (0,3) else 'Radio A0 interrumpida: faltó audio' if int(status.state)==4 else f'Radio A0: error {status.reason}'
            self.stop(reason=message,status=status);self.state.setText(message)
            self._refresh_generator_status()
