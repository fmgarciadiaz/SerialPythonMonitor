from monitor.v21.ui.number_format import number, formats
"""Stepped sine sweep and synchronous two-channel transfer measurement."""
import os
os.environ["PYQTGRAPH_QT_LIB"] = "PySide6"
import time
import numpy as np
from monitor.v21.ui.qt_environment import prepare_platform_plugins
prepare_platform_plugins()
from PySide6 import QtWidgets, QtGui, QtCore
from monitor.v21.ui.status_widgets import StatusLabel
import pyqtgraph as pg
if pg.Qt.QT_LIB != "PySide6":
    raise RuntimeError("Arduscopio Q requiere pyqtgraph con PySide6; iniciar en un proceso Qt separado.")
from monitor.v21.receiver.unoq_generator import GeneratorConfig
from monitor.v21.receiver.unoq_switch import Phase
from monitor.v21.analysis.bode_calibration import load_reference, correct_transfer
from monitor.v21.analysis.bode_timing import pair_delay_us, correct_phase
from monitor.v21.scope.plot_fill import area_polygons


def render_envelope(x, y, bins=1024):
    """Bound drawing cost; keep extrema and conservatively preserve missing bands."""
    x, y = np.asarray(x), np.asarray(y)
    if len(x) <= bins*2:
        return x, y
    indices=[];values=[]
    for chunk in np.array_split(np.arange(len(x)),bins):
        block=y[chunk]
        if not np.all(np.isfinite(block)):
            # Never join across a missing phase/reference in a reduced bucket.
            indices.append(chunk[0]);values.append(np.nan)
            continue
        chosen=sorted(set((0,len(chunk)-1,int(np.argmin(block)),int(np.argmax(block)))))
        indices.extend(chunk[chosen]);values.extend(block[chosen])
    return x[indices], np.asarray(values)


def tone_transfer(t, vin, vout, frequency):
    t = np.asarray(t, dtype=float)
    vin, vout = np.asarray(vin), np.asarray(vout)
    if len(t) < 16 or not np.all(np.isfinite([t, vin, vout])):
        raise ValueError('Bloque inválido')
    angle = 2*np.pi*frequency*(t-t[0])
    basis = np.column_stack((np.cos(angle), np.sin(angle), np.ones(len(t))))
    a = np.linalg.lstsq(basis, vin, rcond=None)[0]
    b = np.linalg.lstsq(basis, vout, rcond=None)[0]
    x, y = complex(a[0], -a[1]), complex(b[0], -b[1])
    if abs(x) < .001:
        raise ValueError('Referencia de entrada insuficiente en A2')
    if np.std(vin-basis@a) > abs(x)*.3:
        raise ValueError('Entrada sin estabilizar o demasiado ruido')
    if np.ptp(vout) == 0:
        return float('-inf'), float('nan')
    ratio = y/x
    residual = vout-basis@b
    variance = float(residual@residual)/max(1, len(t)-3)
    covariance = np.linalg.pinv(basis.T@basis)*variance
    uncertainty = np.sqrt(max(covariance[0,0], covariance[1,1], 0))
    gain = 20*np.log10(abs(ratio)) if abs(ratio) > 0 else float('-inf')
    phase = np.angle(ratio, deg=True) if abs(y) > max(3*uncertainty, 1e-14) else float('nan')
    return gain, phase


def decade_frequencies(start, end, points_per_decade):
    logs = np.arange(0, np.log10(end/start), 1/points_per_decade)
    frequencies = np.append(start*10**logs, end)
    return np.unique(np.round(frequencies*1000)/1000)


class BodeFrequencySpinBox(QtWidgets.QDoubleSpinBox):
    def __init__(self):
        super().__init__()
        self.setGroupSeparatorShown(True)
        self.setDecimals(3)
        self.setKeyboardTracking(False)

    def textFromValue(self, value):
        return self.locale().toString(float(value), 'f', 3).rstrip('0').rstrip(self.locale().decimalPoint())


class BodeSweep:
    def __init__(self, spectral, form):
        self.spectral, self.owner = spectral, spectral.owner
        self.active = False
        self.waiting = False
        self.config = None
        self.previous = None
        self.result = []
        self.history = []
        self.history_profiles = []
        self.history_instruments = []
        self.history_methods = []
        self.history_delays = []
        self.result_delay_us = 0.0
        self.result_instrument = None
        self.result_method = 'tone'
        self.result_profile = None
        self.reference = load_reference()
        self.curve_sets = [spectral.curves]
        for _ in range(4):
            self.curve_sets.append([plot.plot() for plot in spectral.plots])
        self.shadows = []
        for _ in range(5):
            pair = [plot.plot() for plot in spectral.plots]
            for curve in pair: curve.setZValue(-5)
            self.shadows.append(pair)
        self.buffer = []
        self.anchor = None
        self.deadline = 0
        self.locked = []
        self.start = BodeFrequencySpinBox(); self.start.setRange(.1,150000); self.start.setValue(20); self.start.setSuffix(' Hz')
        self.end = BodeFrequencySpinBox(); self.end.setRange(.1,150000); self.end.setValue(5000); self.end.setSuffix(' Hz')
        self.points = QtWidgets.QSpinBox(); self.points.setRange(1,100); self.points.setValue(10)
        self.points.setToolTip('Puntos espaciados uniformemente en log10(f). Cada década completa tiene la misma densidad; incluye el extremo final.')
        self.settle = QtWidgets.QSpinBox(); self.settle.setRange(0,60000); self.settle.setValue(200); self.settle.setSuffix(' ms')
        self.cycles = QtWidgets.QSpinBox(); self.cycles.setRange(1,64); self.cycles.setValue(3)
        self.settle.setToolTip('Espera fija después del cambio de frecuencia. No depende del período de la onda.')
        self.cycles.setToolTip('Ciclos estables usados para medir amplitud y fase; más ciclos permiten promediar más ruido.')
        for text, widget in [('Desde',self.start),('Hasta',self.end),('Puntos / década',self.points),('Asentamiento',self.settle),('Ciclos a medir',self.cycles)]: form.addRow(text,widget)
        self.estimate = QtWidgets.QLabel()
        self.estimate.setWordWrap(True)
        form.addRow(self.estimate)
        for spin in (self.start,self.end,self.points,self.settle,self.cycles):
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(self.update_estimate)
        self.update_estimate()
        self.coverage = StatusLabel()
        self.coverage.setWordWrap(True)
        form.addRow(self.coverage)
        self.curve_labels = QtWidgets.QLabel('1  2  3  4  5')
        self.curve_labels.setWordWrap(False)
        form.addRow(self.curve_labels)
        self.correction = QtWidgets.QCheckBox('Corregir (estimado)')
        self.correction.setChecked(True)
        self.correction.setToolTip('Compensa el retardo ADC estimado. Desmarcar para ver los datos crudos.')
        self.correction.toggled.connect(self.draw)
        form.addRow(self.correction)
        self.log_frequency = QtWidgets.QCheckBox('Eje X logarítmico')
        self.log_frequency.setChecked(True)
        self.log_frequency.toggled.connect(self.change_axis)
        form.addRow(self.log_frequency)
        self.button = QtWidgets.QPushButton('↻')
        self.button.setToolTip('Repetir: iniciar una nueva comparación')
        self.button.setAccessibleName('Repetir Bode')
        self.button.clicked.connect(lambda:self.cancel('Cancelado') if self.active else self.begin())
        self.add_button = QtWidgets.QPushButton('▶')
        self.add_button.setToolTip('Agregar una tanda de medición')
        self.add_button.setAccessibleName('Agregar tanda Bode')
        self.add_button.clicked.connect(lambda:self.begin(add=True))
        buttons = QtWidgets.QHBoxLayout()
        buttons.addWidget(self.add_button); buttons.addWidget(self.button)
        form.addRow(buttons)
        self.status = StatusLabel('A2 = entrada · A3 = salida\nGanancia y fase: CH2 / CH1')
        self.status.setStyleSheet('color:#aeb8c8; background:transparent; border:none;')
        self.status.setWordWrap(True); form.addRow(self.status)
        from monitor.v21.app import GeneratorComboBox
        self.reference_channel=GeneratorComboBox();self.response_channel=GeneratorComboBox()
        for label,combo,default in (('Referencia X',self.reference_channel,'CH1'),('Respuesta Y',self.response_channel,'CH2')):
            combo.setProperty('centerInWholeBox',True)
            combo.addItems(['CH1','CH2','FILTER']);combo.setCurrentText(default)
            for index in range(combo.count()):
                combo.setItemData(index,QtCore.Qt.AlignmentFlag.AlignCenter,QtCore.Qt.ItemDataRole.TextAlignmentRole)
            form.addRow(label,combo)
            combo.currentIndexChanged.connect(self.pair_changed)


    def pair(self):
        return self.reference_channel.currentText(),self.response_channel.currentText()

    def pair_label(self):
        x,y=self.pair()
        return f'{y} / {x}'

    def pair_changed(self):
        if self.active:self.cancel('Par de canales cambiado')
        self.result.clear();self.history.clear();self.history_profiles.clear()
        self.history_instruments.clear();self.history_methods.clear();self.history_delays.clear()
        self.result_profile=None
        self.spectral.bode.refresh_reference()
        self.status.setText('Referencia X / respuesta Y · '+self.pair_label())
        self.draw()

    def timing(self, frequency, fs):
        return self.settle.value()/1000, max(self.cycles.value()/frequency, 32/fs)

    def update_estimate(self, *args):
        if self.end.value() <= self.start.value():
            self.estimate.setText('Elegir inicio menor que final.'); return
        config = getattr(self.owner, 'applied_configuration', None)
        fs = config.rate if config is not None else 31250
        frequencies = decade_frequencies(self.start.value(),self.end.value(),self.points.value())
        seconds = sum(sum(self.timing(frequency,fs)) for frequency in frequencies)
        duration = f'{number(seconds, formats.n_1f)} s' if seconds < 60 else f'{number(seconds/60, formats.n_1f)} min'
        self.estimate.setText(f'{len(frequencies)} frecuencias · {duration}')

    def change_axis(self):
        if self.spectral.mode == 3:
            self.spectral.configure_plots()
            self.draw()

    def begin(self, add=False):
        if self.active: return
        if add and self.result and len(self.history) >= 4:
            self.status.setText('Máximo de cinco curvas. Repetir inicia una nueva comparación.'); return
        owner = self.owner
        if owner.serial_worker is None or not owner.is_running:
            self.status.setText('Conectar el Q y activar RUN para medir Bode.'); return
        if owner._wav_active or owner._wav_preparing:
            self.status.setText('Detener la reproducción Wav antes de medir Bode.'); return
        if owner._auto_apply_timer.isActive() or not owner.config_rate_combo.isEnabled():
            self.status.setText('Esperar la confirmación de adquisición antes de iniciar Bode.'); return
        for spin in (self.start,self.end,self.points,self.settle,self.cycles): spin.interpretText()
        fs = owner.applied_configuration.rate
        if self.start.value() >= self.end.value() or self.end.value() >= .45*fs:
            self.status.setText(f'Rango inválido: inicio < final < {number(fs*.45, formats.n__0f)} Hz ({number(.45, formats.n_2f)} Fs).'); return
        if not owner._generator_state_known or owner._generator_requested is not None:
            self.status.setText('Esperar confirmación del generador antes de iniciar Bode.'); return
        try:
            delay_us = pair_delay_us(owner.applied_configuration, self.pair(), owner.filter_config.source)
            self.stimulus = owner._generator_config()
            self.previous = owner._generator_active
            if self.stimulus.high-self.stimulus.low < 10:
                raise ValueError('Elegir una amplitud mayor en el generador.')
        except ValueError as exc:
            self.status.setText(str(exc)); return
        self.frequencies = decade_frequencies(self.start.value(), self.end.value(), self.points.value())
        if add:
            if self.result:
                self.history.append(list(self.result))
                self.history_profiles.append(self.result_profile)
                self.history_instruments.append(self.result_instrument)
                self.history_methods.append(self.result_method)
                self.history_delays.append(self.result_delay_us)
        else:
            self.history.clear()
            self.history_profiles.clear()
            self.history_instruments.clear(); self.history_methods.clear(); self.history_delays.clear()
        self.result_profile = owner.applied_configuration
        self.result_delay_us = delay_us
        self.result_instrument = self.spectral.bode.instrument if self.pair()==('CH1','CH2') else None
        self.result_method = 'tone'
        self.index = 0; self.result.clear(); self.invalid_points = []; self.active = True
        self.add_button.setEnabled(False)
        self.coverage.clear()
        owner._generator_timer.stop()
        owner._generator_dirty = False
        owner.single_shot_armed = False
        controls = owner._generator_controls + [owner.generator_frequency_dial, owner.generator_final_frequency_dial, owner.wav_amplitude_box, owner.config_bits_combo,
            owner.config_rate_combo, owner.destination_combo, self.start,self.end,self.points,self.settle,self.cycles,
            owner.single_btn,self.reference_channel,self.response_channel]
        self.locked = [(control, control.isEnabled()) for control in controls]
        for control, _ in self.locked: control.setEnabled(False)
        self.button.setText('■'); self.button.setToolTip('Cancelar barrido')
        self.spectral.reset(); self.spectral.configure_plots()
        self.draw()
        self.next_tone()

    def next_tone(self):
        frequency = round(self.frequencies[self.index]*1000)
        self.config = GeneratorConfig(1,1,0,frequency,frequency,self.stimulus.low,self.stimulus.high,1000)
        self.frequency = frequency/1000
        self.waiting = True; self.anchor = None; self.buffer.clear()
        self.last_timestamp = None
        self.deadline = time.monotonic()+10
        self.owner._generator_requested = self.config
        try:
            self.owner.serial_worker.request_generator(self.config)
        except Exception as exc:
            self.cancel(f'No se pudo iniciar el tono: {exc}'); return
        self.status.setText(f'{self.index+1}/{len(self.frequencies)} · {number(self.frequency, formats.ng)} Hz · esperando Q…')

    def confirmed(self, reply):
        if not self.active or not self.waiting: return
        # The receiver already correlates REJECTED replies with the pending id.
        # Their requested payload is intentionally decoded as None.
        if reply.phase == Phase.APPLIED and reply.active != self.config: return
        if reply.phase == Phase.REJECTED:
            self.cancel(f'Q rechazó el tono: {reply.reason.name}')
        elif reply.phase == Phase.APPLIED and reply.active == self.config:
            self.waiting = False
            settle, duration = self.timing(self.frequency,self.owner.applied_configuration.rate)
            self.deadline = time.monotonic()+settle+duration+max(10, (settle+duration)*.2)
            self.status.setText(f'{self.index+1}/{len(self.frequencies)} · {number(self.frequency, formats.ng)} Hz · midiendo…')

    def batch(self, batch):
        if not self.active or self.waiting: return
        settle, duration = self.timing(self.frequency,self.owner.applied_configuration.rate)
        for sample in batch:
            if not all(key in sample for key in ('Tiempo (us)',*self.pair())):
                self.cancel('Bode requiere timestamps y los dos canales.'); return
            t = sample['Tiempo (us)']*1e-6
            nominal = 1/self.owner.applied_configuration.rate
            if self.last_timestamp is not None:
                delta = t-self.last_timestamp
                if delta <= 0 or abs(delta-nominal)>max(1.1e-6, nominal*.25):
                    self.cancel('Discontinuidad de adquisición'); return
            self.last_timestamp = t
            if self.anchor is None: self.anchor = t
            if t-self.anchor < settle: continue
            self.buffer.append((t,sample[self.pair()[0]],sample[self.pair()[1]]))
            if len(self.buffer) > 2000000:
                self.cancel('Bloque demasiado grande: aumentar frecuencia inicial.'); return
            if t-self.anchor >= settle+duration:
                data = np.asarray(self.buffer)
                dt = np.diff(data[:,0]); nominal = 1/self.owner.applied_configuration.rate
                try:
                    if np.any(dt<=0) or np.any(np.abs(dt-nominal)>max(1.1e-6, nominal*.25)):
                        raise ValueError('Discontinuidad de adquisición')
                    gain, phase = tone_transfer(data[:,0],data[:,1],data[:,2],self.frequency)
                    self.result.append((self.frequency,gain,phase))
                except ValueError as exc:
                    if 'Discontinuidad' in str(exc):
                        self.cancel(str(exc)); return
                    self.result.append((self.frequency,float('nan'),float('nan')))
                    self.invalid_points.append((self.frequency,str(exc)))
                self.draw()
                self.index += 1
                if self.index == len(self.frequencies):
                    undefined = sum(np.isnan(p) and not np.isnan(g) for _,g,p in self.result)
                    self.cancel(f'Barrido terminado · {number(self.frequencies[0], formats.ng)}–{number(self.frequencies[-1], formats.ng)} Hz · {len(self.invalid_points)} referencias inválidas · {undefined} fases indeterminadas'); return
                self.next_tone()
                return  # Discard the rest of the batch from the previous tone.

    def draw(self):
        for curves in self.curve_sets + self.shadows:
            for curve in curves: curve.setData([], [])
        for index, result in enumerate(self.history + [self.result]):
            self.draw_curve(result, index)
        results=self.history+[self.result]
        self.curve_labels.setText(' &nbsp; '.join(
            f'<span style="color:{self.owner.channel_palette[index] if index<len(results) and results[index] else "#586170"}">{index+1}</span>'
            for index in range(5)))
        self.curve_labels.setToolTip('Tandas de medición · colores de las curvas disponibles')
        self.curve_labels.show()
        self.coverage.setVisible(bool(self.result) and not getattr(self.owner,'_central_status_ready',False))
        self.spectral.refresh_bode_view()
        if not self.result: return
        data = np.asarray(self.result)
        target = len(self.frequencies) if hasattr(self, 'frequencies') else len(data)
        gains = int(np.count_nonzero(~np.isnan(data[:,1])))
        phases = int(np.count_nonzero(np.isfinite(data[:,2])))
        self.coverage.setText(f'Ganancia: {gains}/{target} · Fase: {phases}/{target}')
        if self.correction.isChecked() and self.result_profile is not None:
            reference, instrument = self.reference_for(len(self.history), self.result_profile)
            _, corrected = correct_transfer(data, reference, self.result_profile, instrument)
            self.coverage.setText(self.coverage.text()+f'\nCorrección: {int(corrected.sum())} medidos · {len(data)-int(corrected.sum())} estimados')
        self.coverage.setToolTip('Cada marcador es una frecuencia medida. La fase se omite cuando no se puede resolver, sin descartar la ganancia.')

    def draw_curve(self, result, index):
        if not result: return
        data = np.asarray(result)
        profiles = self.history_profiles + [self.result_profile]
        profile = profiles[index] if index < len(profiles) else None
        data = self.display_data(data, index, profile)
        color = self.owner.channel_palette[index]
        for i in range(2):
            values = data[:,1].copy() if i == 0 else data[:,2].copy()
            if i == 0:
                zero = np.isneginf(values)
                finite = values[np.isfinite(values)]
                floor = min(-160, float(finite.min())-20) if len(finite) else -160
                values[zero] = floor
                suffix = f' · cero: −∞ dB (piso visual {number(floor, formats.ng)} dB)' if np.any(zero) else ''
                self.spectral.plots[0].setTitle('Ganancia '+self.pair_label()+suffix)
            if i == 1:
                valid = np.isfinite(values)
                starts = np.flatnonzero(valid & ~np.r_[False, valid[:-1]])
                ends = np.flatnonzero(valid & ~np.r_[valid[1:], False])+1
                for start, end in zip(starts, ends):
                    values[start:end] = np.rad2deg(np.unwrap(np.deg2rad(values[start:end])))
            xdraw, ydraw = render_envelope(data[:,0],values)
            self.curve_sets[index][i].setData(xdraw,ydraw, pen=color,
                symbol='o' if len(data)<=512 else None, symbolSize=4,
                symbolPen=None, symbolBrush=color, connect='finite')
            shadow = QtGui.QColor(color)
            shadow.setAlpha(38)
            finite = values[np.isfinite(values)]
            bottom = float(finite.min()-max(3, np.ptp(finite)*.1)) if len(finite) else -160
            xfill, yfill = area_polygons(xdraw, ydraw, bottom)
            self.shadows[index][i].setData(xfill, yfill,
                pen=None, fillLevel='enclosed', fillBrush=pg.mkBrush(shadow), connect='finite')

    def display_data(self, data, index, profile):
        # Measured calibration already includes rank skew: never subtract twice.
        raw = np.asarray(data, dtype=float)
        corrected = np.zeros(len(raw), dtype=bool)
        data = raw.copy()
        if self.correction.isChecked() and profile is not None:
            reference, instrument = self.reference_for(index, profile)
            data, corrected = correct_transfer(raw, reference, profile, instrument)
        if self.correction.isChecked() and profile is not None:
            delays = self.history_delays + [self.result_delay_us]
            delay = delays[index] if index < len(delays) else 0.0
            estimated = correct_phase(raw, delay)
            data[~corrected] = estimated[~corrected]
        return data

    def reference_for(self, index, profile):
        from monitor.v21.analysis.bode_calibration import find_reference
        if self.pair()!=('CH1','CH2'):return None,None
        if index < len(self.history):
            instrument = self.history_instruments[index] if index < len(self.history_instruments) else None
            method = self.history_methods[index] if index < len(self.history_methods) else None
        else:
            instrument, method = self.result_instrument, self.result_method
        if instrument is None or instrument != self.spectral.bode.instrument:
            return None, None
        return find_reference(instrument, profile, method), instrument

    def tick(self):
        if self.active and (not self.owner.is_running or self.owner.serial_worker is None):
            self.cancel('Barrido detenido')
        elif self.active and time.monotonic()>self.deadline:
            self.cancel('Sin confirmación o sin suficientes muestras del Q')

    def cancel(self, text='Cancelado', restore=True):
        if not self.active: return
        self.active = False; self.waiting = False; self.buffer.clear()
        for control, enabled in self.locked: control.setEnabled(enabled)
        self.locked.clear(); self.button.setText('↻'); self.button.setToolTip('Repetir: iniciar una nueva comparación'); self.status.setText(text)
        self.add_button.setEnabled(len(self.history) < 4 or not self.result)
        if restore and self.owner.serial_worker is not None and self.previous is not None:
            self.owner._generator_requested = self.previous
            try: self.owner.serial_worker.request_generator(self.previous)
            except Exception as exc: self.status.setText(f'{text}. No se pudo restaurar generador: {exc}')
