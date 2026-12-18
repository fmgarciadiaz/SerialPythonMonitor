"""Preferences from the last clean shutdown of the desktop monitor."""
import json
import math
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from monitor.v21.receiver.unoq_acquisition import Configuration
from monitor.v21.scope.trace_lag import MAX_RADIO_LAG_SECONDS
from monitor.v21.ui.segmented_selector import SegmentedSelector

SESSION = 'monitor-v21/clean-session-1'
ACQUISITION = ('destination_combo', 'config_bits_combo', 'config_rate_combo')
MAIN = (
    'trace_mode_combo', 'trace_style_combo', 'chk_auto_gap', 'chk_trace_lag', 'detail_slider',
    'btn_xaxis_toggle', 'filter_source', 'filter_mode', 'filter_preset',
    'filter_design', 'filter_order', 'filter_cut', 'filter_upper',
    'trigger_source_combo', 'trigger_edge_combo', 'dial_trigger_level', 'trigger_checkbox',
    'radio_bandwidth', 'radio_output_rate', 'radio_us', 'radio_scan_threshold',
    'radio_scan_strict', 'radio_adaptive_reduction', 'radio_gain', 'radio_offset',
    'radio_auto_gain', 'generator_wave', 'generator_frequency',
    'generator_final_frequency', 'generator_duration', 'generator_duty',
    'generator_amplitude', 'generator_offset', 'radio_test_tone', 'wav_rate',
    'record_format_combo', 'record_dc_checkbox', 'meas_channel_combo',
)
SPECTRAL = (
    'fft_mode', 'size', 'fft_duration', 'window', 'overlap', 'scale', 'averages',
    'spectrum_view', 'power_scale', 'transfer_view', 'transfer_reference',
    'transfer_response', 'band_low', 'band_high', 'signal_low', 'signal_high',
    'fundamental', 'harmonics', 'seconds', 'remove_dc', 'log_frequency', 'lock_axes',
)
BODE = ('start', 'end', 'points', 'settle', 'cycles', 'correction', 'log_frequency',
        'method', 'duration')
SYNTH = ('preset', 'editor_mode', 'waveform', 'virtual_model', 'output_rate',
         'offset', 'room_mix', 'room_decay')


def _value(control):
    if isinstance(control, QtWidgets.QComboBox):
        data = control.currentData()
        return {'data': data} if data is not None else {'index': control.currentIndex()}
    if isinstance(control, (SegmentedSelector, QtWidgets.QTabWidget)):
        return control.currentIndex()
    if isinstance(control, QtWidgets.QAbstractButton):
        return control.isChecked()
    return control.value()


def _set(control, value):
    if isinstance(control, QtWidgets.QComboBox) and isinstance(value, dict):
        index = control.findData(value['data']) if 'data' in value else value.get('index')
        if type(index) is int and 0 <= index < control.count() and control.model().index(index, 0).flags() & QtCore.Qt.ItemFlag.ItemIsEnabled:
            control.setCurrentIndex(index)
    elif isinstance(control, (SegmentedSelector, QtWidgets.QTabWidget)):
        if type(value) is int and 0 <= value < control.count():
            control.setCurrentIndex(value)
    elif isinstance(control, (QtWidgets.QAbstractButton, QtGui.QAction)):
        if type(value) is bool:
            control.setChecked(value)
    elif isinstance(control, QtWidgets.QDoubleSpinBox) and type(value) in (int, float) and math.isfinite(value):
        control.setValue(max(control.minimum(), min(control.maximum(), value)))
    elif isinstance(control, (QtWidgets.QSpinBox, QtWidgets.QAbstractSlider)) and type(value) is int:
        control.setValue(max(control.minimum(), min(control.maximum(), value)))


def _controls(owner, names):
    for name in names:
        widget = getattr(owner, name, None)
        if isinstance(widget, (QtWidgets.QComboBox, SegmentedSelector, QtWidgets.QTabWidget,
                               QtWidgets.QAbstractButton, QtWidgets.QAbstractSpinBox, QtWidgets.QAbstractSlider)):
            yield name, widget


def _capture(owner, names):
    return {name: _value(widget) for name, widget in _controls(owner, names)}


def _restore(owner, names, saved):
    if isinstance(saved, dict):
        for name, widget in _controls(owner, names):
            if name in saved:
                _set(widget, saved[name])


def capture(window):
    spectral = window.spectral
    scan = getattr(window, '_radio_multiscan', None)
    acquisition = _capture(window, ACQUISITION)
    if scan is not None and scan.active:
        acquisition['config_bits_combo'] = {'data': scan.original.bits}
        acquisition['config_rate_combo'] = {'data': scan.original.rate}
    return {
        'trace_lags': [[list(key), lag] for key, lag in window._fixed_trace_lags.items()],
        'geometry': bytes(window.saveGeometry().toBase64()).decode('ascii'),
        'acquisition': acquisition,
        'ports': getattr(window, '_saved_session_ports',
                         (window.port_combo.currentData(), window.r4_combo.currentData())),
        'show_all_rates': window._show_all_rates,
        'tab': window.trigger_filter_tabs.currentIndex(),
        'main': _capture(window, MAIN),
        'view': [window.h_scale * window._horizontal_dt_us(), window.h_pos, window.v_scale, window.v_pos],
        'mode': spectral.mode,
        'spectral': _capture(spectral, SPECTRAL),
        'fft_sources': [_value(combo) for combo in spectral.channels],
        'fft_selection': spectral._active_scale_plot,
        'spectral_views': [[list(key), value] for key, value in getattr(spectral, '_view_settings', {}).items()],
        'bode_method': spectral.bode.tabs.currentIndex(),
        'bode': [_capture(panel, BODE) for panel in spectral.bode.panels],
        'generator_mode': _value(window.generator_mode),
        'radio_tuning': scan.frequency if scan is not None and scan.active else window.radio_frequency.value(),
        'radio_output': _capture(window.radio_output_panel, ('input_source', 'volume')),
        'wav_path': window.wav_path,
        'wav_channel': window.wav_channel_group.checkedId(),
        'colors': window.channel_colors,
        'visible_channels': {name: action.isChecked() for name, action in window.graph_channel_actions.items()},
        'equalizer': [fader.value() for fader in window.filter_equalizer.sliders],
        'cursors': [[_value(channel), _value(mode)] for channel, mode in zip(window.scope_cursors.channels, window.scope_cursors.modes)],
        'cursor_link': window.scope_cursors.link.isChecked(),
        'synth': _capture(window.fm_panel, SYNTH) if getattr(window, 'fm_panel', None) is not None else {},
    }


def save(settings, state):
    settings.setValue(SESSION, json.dumps(state, ensure_ascii=False))
    settings.sync()


def restore(window, settings):
    # Consume the previous clean exit before applying it. A crash or force quit
    # leaves no reusable session for the following startup.
    payload = settings.value(SESSION, '', type=str)
    settings.remove(SESSION)
    settings.sync()
    if settings.status() != QtCore.QSettings.Status.NoError:
        return False
    try:
        state = json.loads(payload)
    except (TypeError, ValueError):
        return False
    if not isinstance(state, dict) or not all(isinstance(state.get(name), kind) for name, kind in (
            ('acquisition', dict), ('main', dict), ('spectral', dict), ('colors', dict),
            ('visible_channels', dict), ('fft_selection', dict), ('spectral_views', list),
            ('equalizer', list), ('fft_sources', list), ('bode', list), ('cursors', list))):
        return False

    calibrations = state.get('trace_lags', [])
    if isinstance(calibrations, list):
        for entry in calibrations:
            if not isinstance(entry, list) or len(entry) != 2:
                continue
            key, lag = entry
            if (isinstance(key, list) and len(key) == 6
                    and tuple(key[:2]) in (('CH1', 'CH2'), ('CH1', 'RADIO'), ('CH2', 'RADIO'))
                    and all(type(value) is int for value in key[2:])
                    and type(lag) in (float, int) and abs(lag) <= MAX_RADIO_LAG_SECONDS * 1e6):
                window._fixed_trace_lags[tuple(key)] = lag

    spectral = window.spectral
    geometry = state.get('geometry')
    if isinstance(geometry, str):
        window.restoreGeometry(QtCore.QByteArray.fromBase64(geometry.encode()))
    ports = state.get('ports', [])
    if isinstance(ports, list) and len(ports) == 2:
        window._saved_session_ports = tuple(ports)
    window._show_all_rates = state.get('show_all_rates') is True
    _set(window.generator_mode, state.get('generator_mode'))
    _restore(window, ACQUISITION, state.get('acquisition'))
    _restore(window, MAIN, state.get('main'))
    config = Configuration(window.config_bits_combo.currentData(), window.config_rate_combo.currentData())
    window._sync_radio_input_controls(config)
    _set(window.radio_frequency, state.get('radio_tuning'))

    for fader, value in zip(window.filter_equalizer.sliders, state.get('equalizer', [])):
        _set(fader, value)
    _restore(window.radio_output_panel, ('input_source', 'volume'), state.get('radio_output'))
    if getattr(window, 'fm_panel', None) is not None:
        _restore(window.fm_panel, SYNTH, state.get('synth'))

    path = state.get('wav_path')
    if isinstance(path, str) and path and Path(path).is_file():
        window._wav_file_selected(path)
    channel = state.get('wav_channel')
    if type(channel) is int and (button := window.wav_channel_group.button(channel)) is not None:
        button.setChecked(True)
    for name, color in state.get('colors', {}).items():
        if name in window.channel_colors and isinstance(color, str) and QtGui.QColor(color).isValid():
            if name in window.channel_color_buttons:
                window._set_channel_color(name, color)
            else:
                window.channel_colors[name] = color
    for name, value in state.get('visible_channels', {}).items():
        if name in window.graph_channel_actions:
            _set(window.graph_channel_actions[name], value)

    view = state.get('view')
    if isinstance(view, list) and len(view) == 4 and all(type(v) in (float, int) and math.isfinite(v) for v in view):
        duration, position, scale, offset = view
        window.h_pos = int(position)
        window.on_h_scale_changed(round(duration/window._horizontal_dt_us()))
        window.on_v_scale_changed(round(scale*100))
        window.on_v_pos_changed(round(offset*100))
    _restore(spectral, SPECTRAL, state.get('spectral'))
    for widget, value in zip(spectral.channels, state.get('fft_sources', [])):
        _set(widget, value)
    for panel, values in zip(spectral.bode.panels, state.get('bode', [])):
        _restore(panel, BODE, values)
    method = state.get('bode_method')
    if type(method) is int and 0 <= method < spectral.bode.tabs.count():
        spectral.select_bode(method)
    mode = state.get('mode', 0)
    spectral.set_mode(mode if type(mode) is int and 0 <= mode <= 3 else 0)
    spectral._stored_view()
    for entry in state['spectral_views']:
        if not isinstance(entry, list) or len(entry) != 2:
            continue
        key, value = entry
        if (isinstance(key, list) and all(type(part) in (str, int, bool, type(None)) for part in key)
                and isinstance(value, dict) and all(type(value.get(name)) in (int, float)
                    and math.isfinite(value[name]) for name in ('h_scale', 'h_pos', 'v_scale', 'v_pos'))
                and value['h_scale'] > 0 and value['v_scale'] > 0):
            spectral._view_settings[tuple(key)] = value
    for mode in (1, 2):
        selection = state.get('fft_selection', {}).get(str(mode), 0)
        if selection in (None, 0, 1):
            spectral._active_scale_plot[mode] = selection
    spectral._update_scale_selection()
    window._sync_analysis_controls()
    for widgets, values in zip(zip(window.scope_cursors.channels, window.scope_cursors.modes), state.get('cursors', [])):
        if isinstance(values, list):
            for widget, value in zip(widgets, values):
                _set(widget, value)
    _set(window.scope_cursors.link, state.get('cursor_link'))
    _set(window.trigger_filter_tabs, state.get('tab'))
    return True
