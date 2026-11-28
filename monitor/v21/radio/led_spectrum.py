"""Small audio-only spectrum display; independent of the analysis FFT."""
import numpy as np
from PySide6 import QtCore,QtGui,QtWidgets

CENTERS=np.array([63,125,250,500,1000,2000,4000,6000,8000,12000])
BAND_EDGES = np.r_[CENTERS[0]/np.sqrt(2), np.sqrt(CENTERS[:-1]*CENTERS[1:]),
                  CENTERS[-1]*np.sqrt(2)]

class RadioLedSpectrum(QtWidgets.QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setFixedHeight(92)
        self.setToolTip('Espectro de audio · 10 bandas · nivel relativo a escala completa; no modifica el sonido')
        self.samples=np.empty(0);self.key=None;self.rate=40000
        self.levels=np.zeros(10);self.window=np.hanning(2048)
        self._at=None;self._dirty=False;self._volume=None
        self._band_rms=np.zeros(10)
        self._band_slices = ()
        self._normalizer = self.window.size * np.dot(self.window, self.window)
        self._visual_at=None;self._target=np.zeros(10)
        self._background=None;self._background_key=None
        self._off_color=QtGui.QColor('#28332f')
        self._on_colors=tuple(QtGui.QColor('#65c99a' if led<8 else '#e5a34e' if led<10 else '#e56964') for led in range(12))

    def feed(self,audio,key,rate,offset):
        if not self._band_slices or rate != self.rate:
            freqs = np.fft.rfftfreq(self.window.size, 1/rate)
            bounds = np.searchsorted(freqs, np.minimum(BAND_EDGES, rate/2))
            self._band_slices = tuple(slice(lo, hi) for lo, hi in zip(bounds[:-1], bounds[1:]))
        if key!=self.key or rate!=self.rate:
            self.samples=np.empty(0);self.key=key
            self._band_rms.fill(0);self._target.fill(0)
        self.rate=rate
        values=np.asarray(audio)[-2048:]-offset
        if not np.isfinite(values).all():return
        self.samples=np.concatenate((self.samples,values))[-2048:]
        self._dirty=True

    def refresh(self,now,live,volume):
        if self._visual_at is None or now-self._visual_at>=1/30:
            dt=1/30 if self._visual_at is None else min(1.,now-self._visual_at)
            self._visual_at=now
            target=self._target if live and volume else np.zeros(10)
            tau=np.where(target>self.levels,.045,.18)
            levels=self.levels+(target-self.levels)*(1-np.exp(-dt/tau))
            levels=np.where(levels<.002,0,levels)
            if np.max(np.abs(levels-self.levels))>.001:
                self.levels=levels;self.update()
        if self._at is not None and now-self._at<.075:return
        elapsed=.075 if self._at is None else min(1.,now-self._at)
        self._at=now if self._at is None or elapsed>=.15 else self._at+.075
        # Keep the last measured spectrum across visual ticks and rescale it
        # when volume changes, including when coming back from mute.
        if not live:
            self._target.fill(0)
            self._band_rms.fill(0)
            self._volume=None
            return
        measured = self._dirty and len(self.samples)==2048
        if measured:
            values=(self.samples-self.samples.mean())*self.window
            power=np.abs(np.fft.rfft(values))**2
            for i, band in enumerate(self._band_slices):
                self._band_rms[i] = np.sqrt(2*power[band].sum()/self._normalizer)
            self._dirty=False
        if measured or volume!=self._volume:
            self._volume=volume
            db=20*np.log10(np.maximum(1e-12,self._band_rms*volume/(1.65/np.sqrt(2))))
            self._target=np.clip((db+60)/60,0,1)

    def _build_background(self):
        dpr=self.devicePixelRatioF()
        image=QtGui.QPixmap(max(1,round(self.width()*dpr)),max(1,round(self.height()*dpr)))
        image.setDevicePixelRatio(dpr);image.fill(QtCore.Qt.GlobalColor.transparent)
        p=QtGui.QPainter(image)
        p.setFont(self.font())
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(QtGui.QPen(QtGui.QColor('#4a515d'),1))
        p.setBrush(QtGui.QColor('#171c22'))
        p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),6,6)
        font=p.font();font.setPixelSize(9);p.setFont(font)
        width=max(1,self.width()-12)/10
        self._led_rects=[]
        for i,center in enumerate(CENTERS):
            rects=[]
            for led in range(12):
                rect=QtCore.QRectF(6+i*width+3,65-led*4.5,max(2,width-6),3)
                rects.append(rect)
            self._led_rects.append(rects)
            p.setPen(QtGui.QColor('#9ca8b5'))
            label=str(center) if center<1000 else f'{center//1000}k'
            p.drawText(QtCore.QRectF(6+i*width,71,width,15),QtCore.Qt.AlignmentFlag.AlignCenter,label)
        p.end();self._background=image
        self._background_key=(self.width(),self.height(),dpr,self.font().key())

    def paintEvent(self,event):
        if self._background_key!=(self.width(),self.height(),self.devicePixelRatioF(),self.font().key()):self._build_background()
        p=QtGui.QPainter(self);p.drawPixmap(0,0,self._background)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        for i,level in enumerate(self.levels):
            count=max(0.,min(12.,float(level)*12));full=int(count)
            fraction=count-full
            for led,rect in enumerate(self._led_rects[i]):
                color=self._on_colors[led] if led<full else self._off_color
                if led==full and fraction:
                    first,last=self._off_color,self._on_colors[led]
                    color=QtGui.QColor(*(round(a+(b-a)*fraction) for a,b in zip(first.getRgb()[:3],last.getRgb()[:3])))
                p.fillRect(rect,color)
