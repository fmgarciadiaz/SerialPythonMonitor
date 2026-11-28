"""Controls for the RADIO scan and optional audio filter."""
from PySide6 import QtCore, QtWidgets

from monitor.v21.ui.qt_assets import asset


def build_radio_scan_controls(combo_type, control_height):
    scan_options=QtWidgets.QGridLayout()
    scan_options.setSpacing(4)
    scan_options.setColumnStretch(0, 1)
    scan_options.setColumnStretch(1, 1)
    threshold_label=QtWidgets.QLabel('Umbral')
    threshold_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
    threshold_label.setStyleSheet('color:#8f98a8;background:transparent;border:none;padding:0;')
    scan_options.addWidget(threshold_label, 0, 0)
    threshold_combo=combo_type()
    for threshold in (5,10,20,40,60):threshold_combo.addItem(f'{threshold} dB',threshold)
    threshold_combo.setCurrentIndex(threshold_combo.findData(10))
    threshold_combo.setProperty('centerInWholeBox',True)
    threshold_combo.setToolTip('Exceso mínimo sobre el piso de ruido local. Mayor valor reduce candidatos; no identifica una estación AM.')
    strict=QtWidgets.QCheckBox('3/3')
    check_icon=asset('check_neutral.svg')
    strict.setStyleSheet(f'QCheckBox {{background:transparent;border:none;spacing:6px;}} QCheckBox::indicator {{width:14px;height:14px;border:1px solid #737d8d;border-radius:3px;background:#171920;}} QCheckBox::indicator:checked {{image:url("{check_icon}");}} QCheckBox::indicator:unchecked {{image:none;}}')
    strict.setToolTip('Exigir detección en los tres bloques, en lugar de dos')
    threshold_combo.setFixedHeight(control_height)
    threshold_combo.setMinimumWidth(0)
    threshold_combo.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,QtWidgets.QSizePolicy.Policy.Fixed)
    scan_options.addWidget(threshold_combo, 1, 0)
    detect_label = QtWidgets.QLabel('Detect')
    detect_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
    detect_label.setStyleSheet(threshold_label.styleSheet())
    scan_options.addWidget(detect_label, 0, 1)
    scan_options.addWidget(strict, 1, 1,
                           QtCore.Qt.AlignmentFlag.AlignCenter)
    adaptive = QtWidgets.QCheckBox('Filtro adaptativo')
    adaptive.setChecked(True)
    adaptive.setStyleSheet(strict.styleSheet())
    adaptive.setToolTip(
        'Atenúa el ruido de fondo del audio demodulado. Añade 12,8 ms a 20 o 40 kHz.'
    )
    scan_options.addWidget(adaptive, 2, 0, 1, 2,
                           QtCore.Qt.AlignmentFlag.AlignCenter)
    return scan_options, threshold_combo, strict, adaptive
