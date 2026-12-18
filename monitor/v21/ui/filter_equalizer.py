"""Compact six-band controls for the FILTER panel."""
from PySide6 import QtCore, QtGui, QtWidgets

from monitor.v21.dsp.digital_filter import EQ_BANDS, EQ_GAIN_LIMIT, equalizer_centers


class EqualizerFader(QtWidgets.QSlider):
    def paintEvent(self, event):
        super().paintEvent(event)
        option = QtWidgets.QStyleOptionSlider()
        self.initStyleOption(option)
        style = self.style()
        control = QtWidgets.QStyle.ComplexControl.CC_Slider
        handle_control = QtWidgets.QStyle.SubControl.SC_SliderHandle
        painter = QtGui.QPainter(self)
        for gain in range(self.minimum(), self.maximum() + 1, 3):
            option.sliderPosition = gain
            handle = style.subControlRect(control, option, handle_control, self)
            y = handle.center().y()
            major = gain % 6 == 0
            length = 5 if major else 3
            color = '#435263' if major else '#303a48'
            if gain == 0 and self.isEnabled():
                color = '#50827f'
            painter.setPen(QtGui.QColor(color))
            for edge, direction in ((handle.left() - 3, -1), (handle.right() + 3, 1)):
                painter.drawLine(edge, y, edge + direction * length, y)


class FilterEqualizer(QtWidgets.QFrame):
    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('filterEqualizer')
        self.setStyleSheet("""
            QFrame#filterEqualizer {
                background:#1b2029; border:1px solid #323946; border-radius:7px;
            }
            QLabel {background:transparent; border:none; padding:0;}
            QSlider::groove:vertical {
                width:4px; background:#11161e; border-radius:2px;
            }
            QSlider::groove:vertical:focus {background:#293f49;}
            QSlider::add-page:vertical {background:#28413e; border-radius:2px;}
            QSlider::add-page:vertical:disabled {background:#252f35;}
            QSlider::handle:vertical {
                height:7px; margin:0 -6px; border:1px solid #579d98;
                border-radius:3px;
                background:qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #477b7b, stop:0.48 #477b7b, stop:0.49 #94d5cc,
                    stop:0.65 #94d5cc, stop:0.66 #294d53, stop:1 #294d53);
            }
            QSlider::handle:vertical:hover {background:#54a198;}
            QSlider::handle:vertical:disabled {background:#303c46; border-color:#53636d;}
        """)
        layout = QtWidgets.QGridLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(3)
        self.sliders = []
        self.frequencies = []
        self.rate = None
        self.apply_timer = QtCore.QTimer(self)
        self.apply_timer.setSingleShot(True)
        self.apply_timer.setInterval(140)
        self.apply_timer.timeout.connect(self.changed)
        centered = QtCore.Qt.AlignmentFlag.AlignCenter
        for band in range(EQ_BANDS):
            slider = EqualizerFader(QtCore.Qt.Orientation.Vertical)
            slider.setRange(-EQ_GAIN_LIMIT, EQ_GAIN_LIMIT)
            slider.setPageStep(3)
            slider.setFixedSize(36, 100)
            gain = QtWidgets.QLabel('0 dB')
            gain.setStyleSheet('color:#92d4cc;font-size:9px;')
            frequency = QtWidgets.QLabel()
            frequency.setStyleSheet('color:#aeb8c8;font-size:9px;')
            layout.setColumnStretch(band, 1)
            layout.addWidget(gain, 0, band, centered)
            layout.addWidget(slider, 1, band, centered)
            layout.addWidget(frequency, 2, band, centered)
            slider.valueChanged.connect(lambda value, readout=gain: self._gain_changed(value, readout))
            self.sliders.append(slider)
            self.frequencies.append(frequency)

    def _gain_changed(self, value, label):
        label.setText(f'{value:+} dB'.replace('-', '−') if value else '0 dB')
        self.apply_timer.start()

    def set_rate(self, rate):
        if rate == self.rate:
            return
        self.rate = rate
        for index, (center, label, slider) in enumerate(zip(
                equalizer_centers(rate), self.frequencies, self.sliders)):
            hz = f'{center:.0f} Hz' if center < 1000 else f'{center/1000:.1f} kHz'
            hz = hz.replace('.', ',')
            kind = 'Graves' if index == 0 else 'Agudos' if index == EQ_BANDS - 1 else 'Banda'
            label.setText(hz)
            slider.setAccessibleName(f'{kind} · {hz}')
            slider.setToolTip(f'{kind} · {hz} · ±{EQ_GAIN_LIMIT} dB')

    def gains(self):
        return tuple(slider.value() for slider in self.sliders)
