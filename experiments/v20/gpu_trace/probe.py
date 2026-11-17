"""Isolated Qt CPU/OpenGL trace probe. No acquisition, Q, or product settings."""
import argparse
import json
import sys
import time
from pathlib import Path
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets, QtOpenGLWidgets

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from monitor.v20.temporal_raster import reduce_dense_trace, prepare_vertices
from pyqtgraph.graphicsItems.PlotCurveItem import arrayToLineSegments


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=('cpu','gpu'),required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--samples',type=int,choices=(40000,2000000),default=2000000)
    p.add_argument('--frames',type=int,default=180)
    p.add_argument('--swap-interval',type=int,choices=(0,1),default=1)
    p.add_argument('--pen-width',type=float,default=1.)
    p.add_argument('--period',type=int,default=20)
    p.add_argument('--device-space',action='store_true')
    p.add_argument('--dynamic',action='store_true')
    p.add_argument('--align-pixels',action='store_true')
    p.add_argument('--signal',choices=('square','gap'),default='square')
    args=p.parse_args()
    if not 30<=args.frames<=600:p.error('Use 30 to 600 frames')
    if args.period<2:p.error('Period must be at least 2 samples')
    out=args.output.resolve()
    if not out.is_relative_to(ROOT/'diagnosticos/resultados_v20'):p.error('Use V20 diagnostics')
    out.mkdir(parents=True,exist_ok=False)
    surface=QtGui.QSurfaceFormat.defaultFormat()
    surface.setSwapInterval(args.swap_interval)
    QtGui.QSurfaceFormat.setDefaultFormat(surface)
    app=QtWidgets.QApplication([])
    app.setApplicationName('Arduscopio Q · prueba gráfica aislada')
    # Prepare real-valued square data once, retaining raw arrays independently.
    x=np.arange(args.samples,dtype=float)
    y=np.where(np.arange(args.samples)%args.period<args.period/2,1.,-1.)
    if args.signal=='gap':y[args.samples*2//5:args.samples*3//5]=np.nan
    # Alternate immutable simulated input blocks; generation is outside timing,
    # like real acquisition. Dynamic timing includes reduction and geometry.
    inputs=(y,y*.8)
    def prepare(values,scale):
        start=time.perf_counter()
        reduced=reduce_dense_trace(x,values,0,x[-1],1000,True,False,1.)
        rx,ry=reduced if reduced is not None else (x,values)
        rx,ry=prepare_vertices(rx,ry,True,True,False,1.,reduced is None)
        xp=rx*(1000/x[-1])*scale;yp=(250-ry*180)*scale
        if args.align_pixels:
            physical_scale=app.primaryScreen().devicePixelRatio()/scale
            xp=(np.floor(xp*physical_scale)+.5)/physical_scale
            yp=(np.floor(yp*physical_scale)+.5)/physical_scale
        return arrayToLineSegments(xp,yp,'finite',True),len(rx),(time.perf_counter()-start)*1000
    scale=app.primaryScreen().devicePixelRatio() if args.device_space else 1.
    segments,point_count,prepare_ms=prepare(y,scale)
    preparations=[];totals=[]
    capturing=False
    durations=[];events=[];exposed=[];swaps=[];engines=set()
    deadline=time.monotonic()+15
    class Draw:
        def draw(self):
            nonlocal segments,point_count
            before=time.perf_counter()
            if args.dynamic:
                segments,point_count,cost=prepare(inputs[0 if capturing else len(events)%2],scale)
                preparations.append(cost)
            draw_started=time.perf_counter()
            painter=QtGui.QPainter(self)
            engines.add(str(painter.paintEngine().type()))
            painter.fillRect(self.rect(),QtGui.QColor('#101820'))
            if args.device_space:painter.scale(1/scale,1/scale)
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing,False)
            pen=QtGui.QPen(QtGui.QColor('#4bc9c2'));pen.setWidthF(args.pen_width);pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawLines(*segments.drawargs())
            painter.end()
            if args.backend=='gpu':self.context().functions().glFinish()
            durations.append((time.perf_counter()-draw_started)*1000)
            totals.append((time.perf_counter()-before)*1000)
            events.append(time.monotonic())
            exposed.append(bool(self.windowHandle() and self.windowHandle().isExposed()))
    class Cpu(QtWidgets.QWidget,Draw):
        def paintEvent(self,event):self.draw()
    class Gpu(QtOpenGLWidgets.QOpenGLWidget,Draw):
        def paintGL(self):self.draw()
    widget=(Gpu if args.backend=='gpu' else Cpu)()
    widget.setFixedSize(1000,500)
    widget.setWindowTitle('Arduscopio Q · '+args.backend.upper()+' · señal simulada')
    if args.backend=='gpu':widget.frameSwapped.connect(lambda:swaps.append(time.monotonic()))
    widget.show()
    def tick():
        nonlocal capturing
        if len(events)>=args.frames or time.monotonic()>deadline:
            timer.stop()
            capturing=True
            # Capture with the same API users see; native DPR is recorded.
            image=widget.grabFramebuffer() if args.backend=='gpu' else widget.grab().toImage()
            image.save(str(out/'trace.png'))
            valid=args.backend=='cpu' or bool(widget.context() and widget.context().isValid())
            stable=durations[10:args.frames]
            timestamps=events[10:args.frames]
            report=dict(backend=args.backend,valid_context=valid,raw_samples=len(x),
                requested_swap_interval=args.swap_interval,
                pen_width=args.pen_width,
                period=args.period,device_space=args.device_space,dynamic=args.dynamic,
                align_pixels=args.align_pixels,
                signal=args.signal,
                actual_swap_interval=widget.context().format().swapInterval() if args.backend=='gpu' and valid else None,
                reduced_points=point_count,prepare_ms=prepare_ms,frames=len(timestamps),
                dynamic_prepare_ms_median=float(np.median(preparations[10:args.frames])) if args.dynamic and len(preparations)>10 else None,
                total_ms_median=float(np.median(totals[10:args.frames])) if len(totals)>10 else None,
                exposed_fraction=float(np.mean(exposed[10:args.frames])) if timestamps else 0,
                paint_fps=(len(timestamps)-1)/(timestamps[-1]-timestamps[0]) if len(timestamps)>1 else 0,
                paint_ms_median=float(np.median(stable)) if stable else None,
                paint_ms_p95=float(np.percentile(stable,95)) if stable else None,
                swaps=len(swaps),paint_engines=sorted(engines),dpr=widget.devicePixelRatioF(),
                timed_out=len(events)<args.frames,
                note='Simulated square; dynamic mode includes fresh reduction/geometry each paint. GPU time includes glFinish. Not full-app FPS or acquisition stability.')
            (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps(report),flush=True)
            widget.close();app.quit()
        else:widget.update()
    timer=QtCore.QTimer();timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
    timer.setInterval(16);timer.timeout.connect(tick);timer.start()
    return app.exec()


if __name__=='__main__':raise SystemExit(main())
