"""Compact discrete selector; animation runs only while selection changes."""
from PySide6 import QtCore, QtGui, QtWidgets


class SegmentedSelector(QtWidgets.QWidget):
    currentIndexChanged = QtCore.Signal(int)

    def __init__(self, parent=None, *, labels=None):
        super().__init__(parent)
        self._items = []
        self._labels = labels
        self._index = -1
        self._position = 0.
        self._animation = QtCore.QVariantAnimation(self)
        self._animation.setDuration(140)
        self._animation.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._animate)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.setFixedHeight(28)

    def addItems(self, items):
        self._items.extend(items)
        if self._index < 0 and self._items:
            self.setCurrentIndex(0)
        self.updateGeometry()
        self.update()

    def count(self):
        return len(self._items)

    def currentIndex(self):
        return self._index

    def currentText(self):
        return self._items[self._index] if self._index >= 0 else ''

    def setCurrentText(self, text):
        if text in self._items:
            self.setCurrentIndex(self._items.index(text))

    def setCurrentIndex(self, index):
        if not 0 <= index < len(self._items) or index == self._index:
            return
        self._index = index
        self._animation.stop()
        if self.isVisible():
            self._animation.setStartValue(self._position)
            self._animation.setEndValue(float(index))
            self._animation.start()
        else:
            self._position = float(index)
            self.update()
        self.currentIndexChanged.emit(index)

    def _animate(self, value):
        self._position = float(value)
        self.update()

    def sizeHint(self):
        return QtCore.QSize(max(120, 48 * len(self._items)), 28)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self._items:
            self.setFocus(QtCore.Qt.FocusReason.MouseFocusReason)
            self.setCurrentIndex(min(len(self._items)-1, max(0, int(event.position().x()*len(self._items)/max(1,self.width())))))
            event.accept()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (QtCore.Qt.Key.Key_Left, QtCore.Qt.Key.Key_Right, QtCore.Qt.Key.Key_Home, QtCore.Qt.Key.Key_End):
            index = (0 if key == QtCore.Qt.Key.Key_Home else len(self._items)-1 if key == QtCore.Qt.Key.Key_End
                     else self._index + (1 if key == QtCore.Qt.Key.Key_Right else -1))
            self.setCurrentIndex(max(0,min(len(self._items)-1,index)))
            event.accept()
        else:
            super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & QtCore.Qt.MouseButton.LeftButton and self._items:
            index = int(event.position().x()*len(self._items)/max(1,self.width()))
            self.setCurrentIndex(max(0,min(len(self._items)-1,index)))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        rect = QtCore.QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        painter.setPen(QtGui.QColor('#495661'))
        painter.setBrush(QtGui.QColor('#222b33'))
        painter.drawRoundedRect(rect,5,5)
        if not self._items:
            return
        width = (self.width()-4)/len(self._items)
        selected = QtCore.QRectF(2+self._position*width,2,width, self.height()-4)
        painter.setPen(QtGui.QColor('#00e5ff' if self.isEnabled() else '#626970'))
        if self.isEnabled():
            fill = QtGui.QLinearGradient(selected.topLeft(),selected.bottomLeft())
            fill.setColorAt(0,QtGui.QColor('#086274'))
            fill.setColorAt(1,QtGui.QColor('#07596b'))
            painter.setBrush(QtGui.QBrush(fill))
        else:
            painter.setBrush(QtGui.QColor('#454b51'))
        painter.drawRoundedRect(selected,4,4)
        labels = self._labels or self._items
        font = self.font()
        font.setPointSizeF(max(8.,font.pointSizeF()-1))
        painter.setFont(font)
        for index,label in enumerate(labels):
            painter.setPen(QtGui.QColor('#edfcff' if index == self._index else '#aab9c4'))
            painter.drawText(QtCore.QRectF(2+index*width,2,width,self.height()-4),QtCore.Qt.AlignmentFlag.AlignCenter,label)
