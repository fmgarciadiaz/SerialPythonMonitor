"""Compact, playable MIDI piano and sustain indicators."""
from PySide6 import QtCore, QtGui, QtWidgets


class MidiMiniPiano(QtWidgets.QWidget):
    """Fixed central two octaves; external notes remain visible in the activity label."""
    note_pressed = QtCore.Signal(int)
    note_released = QtCore.Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(45)
        self.setMinimumWidth(100)
        self.setAccessibleName('Teclado · Do3 a Si4')
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
        self._mouse_note = None
        self.active_notes = frozenset()
        self.last_note = None
        self.base_note = 48

    def set_notes(self, notes):
        active = frozenset(int(note) for note in notes)
        last = int(notes[-1]) if notes else None
        base = 48
        if (active, last, base) == (self.active_notes, self.last_note, self.base_note):
            return
        self.active_notes, self.last_note, self.base_note = active, last, base
        self.setToolTip('Notas MIDI activas: ' + (', '.join(map(str, sorted(active))) or '—'))
        self.update()

    def key_rects(self):
        width = (self.width() - 2) / 14
        whites, blacks = [], []
        white_index = 0
        for note in range(self.base_note, self.base_note + 24):
            if note % 12 in (1, 3, 6, 8, 10):
                blacks.append((note, QtCore.QRectF(1 + white_index * width - width * .31, 1, width * .62, 26)))
            else:
                whites.append((note, QtCore.QRectF(1 + white_index * width, 1, width, 42)))
                white_index += 1
        return whites, blacks

    def note_at(self, position):
        whites, blacks = self.key_rects()
        for note, rect in blacks + whites:
            if rect.contains(position):
                return note
        return None

    def release_mouse_note(self):
        note, self._mouse_note = self._mouse_note, None
        if note is not None:
            self.note_released.emit(note)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.release_mouse_note()
            note = self.note_at(event.position())
            if note is not None:
                self._mouse_note = note
                self.note_pressed.emit(note)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.release_mouse_note()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        if not self.rect().contains(event.position().toPoint()):
            self.release_mouse_note()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.release_mouse_note()
        super().leaveEvent(event)

    def hideEvent(self, event):
        self.release_mouse_note()
        super().hideEvent(event)

    def focusOutEvent(self, event):
        self.release_mouse_note()
        super().focusOutEvent(event)

    def event(self, event):
        if event.type() in (QtCore.QEvent.Type.WindowDeactivate, QtCore.QEvent.Type.UngrabMouse):
            self.release_mouse_note()
        return super().event(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        whites, blacks = self.key_rects()
        for keys, resting in ((whites, '#d9dee6'), (blacks, '#202733')):
            for note, rect in keys:
                color = '#55dfc4' if note == self.last_note else '#78bba9' if note in self.active_notes else resting
                painter.setPen(QtGui.QPen(QtGui.QColor('#36404f'), 1))
                painter.setBrush(QtGui.QColor(color))
                painter.drawRoundedRect(rect, 1.5, 1.5)


class SustainPedalIndicator(QtWidgets.QWidget):
    """Pedal shape mirrors MIDI CC64; it does not change the sustain state."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 45)
        self.active = False
        self.set_active(False)

    def set_active(self, active):
        self.active = bool(active)
        text = 'Pedal · ' + ('pisado' if self.active else 'libre')
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        color = QtGui.QColor('#55dfc4' if self.active else '#697689')
        painter.setPen(QtGui.QPen(color, 1.5))
        painter.setBrush(QtGui.QColor('#234a44' if self.active else '#222a35'))
        painter.drawRoundedRect(QtCore.QRectF(8, 29, 27, 9), 3, 3)
        path = QtGui.QPainterPath()
        path.moveTo(14, 30); path.lineTo(17, 9)
        path.quadTo(18, 5, 22, 7); path.lineTo(28, 11)
        path.lineTo(25, 32); path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(19, 13, 24, 16)
        painter.drawLine(18, 18, 23, 21)
