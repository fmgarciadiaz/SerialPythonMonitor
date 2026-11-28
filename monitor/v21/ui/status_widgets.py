"""Shared status sources and compact, tooltip-backed status boxes."""
from PySide6 import QtCore, QtGui, QtWidgets


class StatusLabel(QtWidgets.QLabel):
    text_changed = QtCore.Signal(str)

    def setText(self, text):
        if text == self.text():
            return
        super().setText(text)
        self.text_changed.emit(text)

    def clear(self):
        self.setText('')


class SingleLineStatusLabel(StatusLabel):
    def setText(self, text):
        text=' '.join(str(text).split())
        self.setToolTip(text)
        super().setText(text)


class StatusValue(QtWidgets.QLabel):
    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setPen(self.palette().color(QtGui.QPalette.ColorRole.WindowText))
        value = self.fontMetrics().elidedText(self.text(), QtCore.Qt.TextElideMode.ElideRight,
                                             self.contentsRect().width())
        painter.drawText(self.contentsRect(), QtCore.Qt.AlignmentFlag.AlignLeft |
                         QtCore.Qt.AlignmentFlag.AlignVCenter, value)


class StatusBox(QtWidgets.QFrame):
    def __init__(self, title):
        super().__init__()
        self.setFixedHeight(34)
        self.setMinimumWidth(0)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
        self.setStyleSheet('StatusBox {background:#171920; border:1px solid #323946; border-radius:6px;} '
                           'QLabel {background:transparent; border:none; padding:0; font-size:11px;}')
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(9,0,9,0);layout.setSpacing(7)
        label = QtWidgets.QLabel(f'{title} ·')
        label.setStyleSheet('color:#8793a5;')
        self.value = StatusValue()
        self.value.setStyleSheet('color:#aeb8c8;')
        self.value.setMinimumWidth(0)
        self.value.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
        layout.addWidget(label);layout.addWidget(self.value,1)

    def update_status(self, text, detail=None):
        value = text.replace('\n',' · ')
        tooltip = detail or text
        if self.value.text() != value:
            self.value.setText(value)
        if self.toolTip() != tooltip:
            self.setToolTip(tooltip)
