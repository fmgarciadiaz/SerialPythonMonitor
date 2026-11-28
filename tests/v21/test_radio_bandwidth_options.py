"""Regression: updating Scan suggestions must not delete 17/20 kHz choices."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from PySide6 import QtCore,QtWidgets
from monitor.v21.radio.am import RADIO_BANDWIDTHS


class BandwidthOptionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        tree=ast.parse((Path(__file__).resolve().parents[2]/'monitor/v21/app.py').read_text())
        method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_update_radio_bandwidth_suggestion')
        namespace=dict(QtCore=QtCore,RADIO_BANDWIDTHS=RADIO_BANDWIDTHS)
        exec(compile(ast.Module(body=[method],type_ignores=[]),'bandwidth_suggestion','exec'),namespace)
        cls.update=staticmethod(namespace[method.name])

    def test_scan_and_retune_preserve_all_widths_and_selected_17_or_20(self):
        combo=QtWidgets.QComboBox()
        for width in RADIO_BANDWIDTHS:combo.addItem(f'{width//1000} kHz',width)
        owner=SimpleNamespace(radio_bandwidth=combo,applied_configuration=SimpleNamespace(actual_rate=2000000),radio_frequency=SimpleNamespace(value=lambda:710),radio_candidates=[])
        for selected in (17000,20000):
            combo.setCurrentIndex(combo.findData(selected))
            for candidates in ([],[dict(frequency=710000,suggested_bandwidth=15000)],[],[dict(frequency=710000,suggested_bandwidth=20000)]):
                owner.radio_candidates=candidates;self.update(owner)
                self.assertEqual(tuple(combo.itemData(i) for i in range(len(RADIO_BANDWIDTHS))),RADIO_BANDWIDTHS)
                self.assertEqual(combo.currentData(),selected)
                self.assertEqual(combo.count(),len(RADIO_BANDWIDTHS)+bool(candidates))

    def test_bandwidth_selects_audio_rate_with_one_reset(self):
        tree=ast.parse((Path(__file__).resolve().parents[2]/'monitor/v21/app.py').read_text())
        method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_radio_bandwidth_changed')
        namespace=dict(QtCore=QtCore)
        exec(compile(ast.Module(body=[method],type_ignores=[]),'bandwidth_changed','exec'),namespace)
        width=QtWidgets.QComboBox();rate=QtWidgets.QComboBox()
        for value in RADIO_BANDWIDTHS:width.addItem(str(value),value)
        for value in (20000,40000):rate.addItem(str(value),value)
        edits=[];signals=[]
        rate.currentIndexChanged.connect(lambda *_:signals.append(True))
        owner=SimpleNamespace(radio_bandwidth=width,radio_output_rate=rate,requires_20khz=False,
            _radio_scan_generation=0,_sync_radio_input_controls=lambda:None,
            _radio_changed=lambda:edits.append(True))
        owner._radio_requires_20khz=lambda:owner.requires_20khz
        for value in (6000,8000,10000,12000,15000,17000,20000,8000):
            width.setCurrentIndex(width.findData(value))
            namespace[method.name](owner)
            self.assertEqual(rate.currentData(),20000 if value<10000 else 40000)
        self.assertEqual(len(edits),8)
        self.assertEqual(signals,[])
        owner.requires_20khz=True
        width.setCurrentIndex(width.findData(20000))
        namespace[method.name](owner)
        self.assertEqual(rate.currentData(),20000)
