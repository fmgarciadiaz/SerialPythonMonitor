import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import time
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np
from PySide6 import QtWidgets
from monitor.v21.app import SerialMonitorWindow
from monitor.v21.synth.synth_midi_display import MidiMiniPiano


class SynthOutputDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_piano_fixed_central_range_and_retains_external_chord(self):
        piano = MidiMiniPiano()
        for note in (0, 11, 60, 69, 127):
            piano.set_notes([note])
            self.assertEqual(piano.base_note, 48)
            self.assertIn(str(note), piano.toolTip())
            whites, blacks = piano.key_rects()
            self.assertEqual((len(whites), len(blacks)), (14, 10))
        piano.set_notes([60, 64, 67])
        self.assertEqual(piano.active_notes, {60, 64, 67})
        self.assertEqual(piano.last_note, 67)
        piano.set_notes([])
        self.assertIsNone(piano.last_note)

    def test_real_pcm_display_and_offset_reach_transport(self):
        with patch('monitor.v21.io.port_discovery.PortDiscovery.start'):
            window = SerialMonitorWindow()
        window.render_timer.stop()
        window._auto_apply_timer.stop()
        panel = window._ensure_fm_panel()
        requests = []
        window.serial_worker = NS(request_wav_levels=lambda *args: requests.append(args))
        now = time.monotonic()
        codes = np.rint((1.65 + np.sin(np.arange(2048)*2*np.pi*1000/20000)) * 4095/3.3)
        panel.source = NS(update=lambda parameters: None, meter_snapshot=(now, 20000, codes, 1.65))
        try:
            panel.offset_dial.setValue(180)
            self.assertAlmostEqual(requests[-1][1], 1.8)
            panel._refresh_output_display()
            self.assertTrue(panel.source.meter_enabled)
            self.assertEqual(len(panel.audio_spectrum.samples), 2048)
            self.assertGreater(panel.audio_spectrum._target[4], .5)
            panel.notes = [(60, 90), (64, 110)]
            panel.sustain_pedal = True
            panel._update_midi_indicators()
            self.assertEqual(panel.piano.last_note, 64)
            self.assertTrue(panel.pedal_indicator.active)
            self.assertIn('Mi4', panel.note_label.text())
            panel.source = None
            panel._refresh_output_display()
            self.assertEqual(len(panel.audio_spectrum.samples), 0)
            self.assertFalse(np.any(panel.audio_spectrum._target))
        finally:
            panel.source = None
            window.serial_worker = None
            window.close()
            self.qt.processEvents()
