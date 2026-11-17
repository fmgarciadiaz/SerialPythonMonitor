"""Regression: updating Scan suggestions must not delete 17/20 kHz choices."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from PySide6 import QtCore,QtWidgets
from monitor.v20.radio_am import RADIO_BANDWIDTHS


class BandwidthOptionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        tree=ast.parse((Path(__file__).resolve().parents[2]/'monitor/v20/app.py').read_text())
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
