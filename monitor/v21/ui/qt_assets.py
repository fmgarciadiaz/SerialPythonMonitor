"""Embedded SVG paths: Qt never opens cloud-backed icon files during acquisition.

Regenerate assets_rc.py with pyside6-rcc after editing assets.qrc or its SVGs.
"""
from PySide6 import QtCore, QtGui

from monitor.v21 import assets_rc  # Registers the immutable Qt resource bundle.


def asset(name):
    return ":/arduscopio/" + name


def add_source_items(combo, sources):
    """Show the connector or signal type for each source."""
    combo.setProperty('compactSourceIcon', True)
    combo.setIconSize(QtCore.QSize(10, 10))
    for source in sources:
        if source in ('OFF', 'Ninguno'):
            combo.addItem(source)
            continue
        symbol = 'bnc' if source in ('CH1', 'CH2') else 'radio' if source == 'RADIO' else 'digital'
        combo.addItem(QtGui.QIcon(asset(f'source_{symbol}.svg')), source)
