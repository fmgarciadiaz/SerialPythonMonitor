import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from types import SimpleNamespace as NS
from unittest.mock import patch
import unittest
import numpy as np
from PySide6 import QtCore, QtGui, QtTest, QtWidgets
from monitor.v21.app import SerialMonitorWindow
from monitor.v21.synth.fm_source import FMSource
from monitor.v21.receiver.unoq_acquisition import Configuration
from monitor.v21.synth.synth_midi_display import MidiMiniPiano


class SynthKeyboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        with patch('monitor.v21.io.port_discovery.PortDiscovery.start'):
            self.w = SerialMonitorWindow()
        self.w.render_timer.stop();self.w._auto_apply_timer.stop()
        self.requests = []

    @property
    def p(self):
        return self.w._ensure_fm_panel()

    def tearDown(self):
        self.w.serial_worker = None
        self.w.close()
        self.w.deleteLater()
        self.qt.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        self.qt.processEvents()
        self.w = None

    def ready_worker(self):
        self.w.serial_worker = NS(request_wav=lambda *args:self.requests.append(args),
                                  request_wav_levels=lambda *args:None,
                                  request_generator=lambda *args:None)
        for i in range(self.w.wav_rate.count()):self.w.wav_rate.model().item(i).setEnabled(True)
        self.w._wav_capable = True;self.w.output_pending = False
        self.w.applied_configuration = Configuration(14, 40000)

    def test_entry_waits_for_connection_and_only_starts_once(self):
        self.assertFalse(hasattr(self.w, 'fm_panel'))
        with patch('monitor.v21.synth.fm_panel.FMPanel.refresh_midi'):
            self.w.generator_mode.setCurrentIndex(5)
        self.assertTrue(self.p._auto_start_pending)
        self.assertTrue(self.p.play.isHidden())
        self.ready_worker();self.w.output_pending = True
        self.p._refresh_output_display()
        self.assertEqual(self.p._start_phase, 'waiting')
        self.assertEqual(self.requests, [])
        self.w.output_pending = False;self.p._continue_start()
        self.assertEqual([r[0] for r in self.requests], [1])
        source = self.p.source
        self.assertEqual((source.rate, source.target_blocks), (20000, 5))
        for editor in (1, 4, 0, 7):
            self.p.editor_mode.setCurrentIndex(editor)
            self.p._refresh_output_display()
        self.assertIs(self.p.source, source)
        self.assertEqual([r[0] for r in self.requests], [1])
        self.assertFalse(source.parameters.gate)

    def test_leaving_cancels_pending_and_clears_notes(self):
        with patch.object(self.p, 'refresh_midi'):
            self.w.generator_mode.setCurrentIndex(5)
        self.p._local_note_on(60)
        self.w.generator_mode.setCurrentIndex(0)
        self.assertFalse(self.p._auto_start_pending)
        self.assertEqual(self.p.notes, [])
        self.ready_worker();self.p._refresh_output_display()
        self.assertEqual(self.requests, [])

    def test_rate_change_queues_stop_then_one_new_source(self):
        with patch.object(self.p, 'refresh_midi'):
            self.w.generator_mode.setCurrentIndex(5)
        self.ready_worker();self.p._ensure_auto_start()
        self.p.status(NS(state=2, accepted=960, played=480, rate=20000))
        self.assertTrue(self.p.output_rate.isEnabled())
        self.p.output_rate.setCurrentIndex(1)
        self.assertEqual([r[0] for r in self.requests], [1,3])
        self.assertEqual(self.p._start_phase, 'waiting')
        self.w._wav_active=False
        self.p._continue_start()
        self.assertEqual([r[0] for r in self.requests], [1,3,1])
        self.assertEqual(self.requests[-1][-1], 40000)
        self.assertEqual(self.p.source.target_blocks, 12)

    def test_failed_start_is_not_retried_by_display_timer(self):
        self.ready_worker()
        self.w.serial_worker.request_wav = lambda *args: (_ for _ in ()).throw(RuntimeError('failed'))
        with patch.object(self.p, 'refresh_midi'):
            self.w.generator_mode.setCurrentIndex(5)
        self.assertIn('failed', self.w.generator_status.text())
        with patch.object(self.p, 'toggle') as toggle:
            for _ in range(3):self.p._refresh_output_display()
            toggle.assert_not_called()

    def test_piano_white_black_and_release_guards(self):
        piano = MidiMiniPiano();piano.resize(280,45);piano.show()
        pressed=[];released=[]
        piano.note_pressed.connect(pressed.append);piano.note_released.connect(released.append)
        whites, blacks = piano.key_rects()
        for note,rect in (whites[0], blacks[0]):
            pos=rect.center().toPoint()
            if note == 48:pos.setY(36)
            QtTest.QTest.mousePress(piano, QtCore.Qt.MouseButton.LeftButton, pos=pos)
            self.assertEqual(pressed[-1], note)
            QtTest.QTest.mouseRelease(piano, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(-5,60))
            self.assertEqual(released[-1], note)
        for event in (QtCore.QEvent(QtCore.QEvent.Type.Leave),
                      QtGui.QFocusEvent(QtCore.QEvent.Type.FocusOut),
                      QtCore.QEvent(QtCore.QEvent.Type.WindowDeactivate)):
            QtTest.QTest.mousePress(piano, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(5,36))
            self.qt.sendEvent(piano,event)
            self.assertIsNone(piano._mouse_note)
        QtTest.QTest.mousePress(piano, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(5,36))
        piano.hide();self.assertIsNone(piano._mouse_note)

    def midi_messages(self, *messages):
        self.p.midi=NS(iter_pending=lambda:iter(messages), close=lambda:None)
        self.p.poll_midi()

    def test_local_and_external_same_note_have_independent_ownership(self):
        self.p._local_note_on(60)
        self.midi_messages(NS(type='note_on',note=60,velocity=90))
        self.p._local_note_off(60)
        self.assertEqual(self.p.notes, [(60,90)])
        self.p._local_note_on(60)
        self.midi_messages(NS(type='note_off',note=60,velocity=0))
        self.assertEqual(self.p.notes, [(60,100)])
        self.p.close_midi();self.assertEqual(self.p.notes, [(60,100)])
        self.p._local_note_off(60);self.assertEqual(self.p.notes, [])

    def test_midi_sustain_and_local_key_coexist(self):
        self.midi_messages(NS(type='note_on',note=72,velocity=90),
                           NS(type='control_change',control=64,value=127),
                           NS(type='note_off',note=72,velocity=0))
        self.p._local_note_on(48);self.p._local_note_off(48)
        self.assertEqual(self.p.notes, [(72,90)])
        self.midi_messages(NS(type='control_change',control=64,value=0))
        self.assertEqual(self.p.notes, [])
        self.assertEqual(self.p.piano.base_note, 48)

    def test_polyphony_limit_follows_output_rate(self):
        self.midi_messages(*(NS(type='note_on', note=note, velocity=100)
                             for note in range(48, 73)))
        parameters = self.p.parameters()
        self.assertEqual(len(parameters.notes), 25)
        FMSource(20000, parameters)
        with self.assertRaisesRegex(ValueError, 'Notas FM'):
            FMSource(40000, parameters)

        self.p.output_rate.setCurrentIndex(self.p.output_rate.findData(40000))
        limited = self.p.parameters()
        self.assertEqual(limited.notes, parameters.notes[-20:])
        FMSource(40000, limited)

    def test_local_parameters_render_audio_and_empty_is_silent(self):
        self.assertEqual(self.p.midi_input.currentIndex(), 0)
        empty=self.p.parameters()
        self.assertFalse(empty.gate);self.assertEqual(empty.notes, ())
        silence=FMSource(20000,empty)._render(slice(0,480),quantize=False)
        self.assertEqual(np.ptp(silence), 0)
        self.p._local_note_on(60)
        parameters=self.p.parameters(self.p.velocity)
        self.assertTrue(parameters.gate);self.assertEqual(parameters.notes, ((60,100),))
        audio=FMSource(20000,parameters)._render(slice(0,480),quantize=False)
        self.assertGreater(np.ptp(audio), 0.001)
        self.p._local_note_off(60)
        self.assertFalse(self.p.parameters().gate)
        self.assertEqual(self.p.parameters().notes, ())
