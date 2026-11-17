"""Real Arduscopio scene with synthetic frames; never connects to Q."""
import argparse,json,sys,time
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PySide6 import QtCore,QtGui,QtWidgets,QtOpenGLWidgets,QtTest

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from monitor.v20 import app as mod
from experiments.v20.gpu_scene.backend import SceneRaster,restore_cpu_viewport


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=('cpu','gpu'),required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--samples',type=int,choices=(40000,2000000),default=2000000)
    p.add_argument('--seconds',type=int,choices=(3,10),default=3)
    p.add_argument('--axis-cache',choices=('on','off'),default='on')
    p.add_argument('--interact',action='store_true')
    p.add_argument('--restore-cpu',action='store_true')
    p.add_argument('--channels',type=int,choices=(1,2),default=1)
    p.add_argument('--compatibility',action='store_true')
    p.add_argument('--signal',choices=('square','noise'),default='square')
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'diagnosticos/resultados_v20'):p.error('Use V20 diagnostics')
    out.mkdir(parents=True,exist_ok=False)
    fmt=QtGui.QSurfaceFormat.defaultFormat();fmt.setSwapInterval(0)
    QtGui.QSurfaceFormat.setDefaultFormat(fmt)
    qt=QtWidgets.QApplication([])
    if args.backend=='gpu':
        mod.TemporalRaster=SceneRaster
        original_plot=mod.TemporalPlotWidget
        class GpuPlot(original_plot):
            def __init__(self,*a,**kw):
                super().__init__(*a,**kw)
                self.setViewport(QtOpenGLWidgets.QOpenGLWidget())
                self.setViewportUpdateMode(QtWidgets.QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        # Install before DisplayFps registers its viewport and plot signals.
        mod.TemporalPlotWidget=GpuPlot
    with patch.object(mod,'usb_devices',return_value=[]):w=mod.SerialMonitorWindow()
    w.render_timer.stop();w.resize(1400,900)
    w.setWindowTitle('Arduscopio Q · escena real · simulación '+args.backend)
    w.show();w.raise_();w.activateWindow();qt.processEvents()
    viewport=w.plot_widget.viewport()
    valid=args.backend=='cpu' or viewport.isValid()
    if not valid:raise RuntimeError('OpenGL context unavailable; product renderer unchanged')
    w.current_dt_us=.5;w.current_fs_hz=2000000;w.x_axis_time_mode=True
    w.trace_mode='Escalón';w.trace_style_combo.setCurrentText('Rápido')
    w.detail_slider.setValue(100);w.h_scale=args.samples
    channels=('CH1','CH2') if args.channels==2 else ('CH1',)
    w.selected_columns={c:c in channels for c in w.known_columns}
    # Match all scene visibility, rather than relying on deferred render setup.
    w._update_curve_items(list(channels))
    for name in ('bottom','left'):
        axis=w.plot_widget.getAxis(name);axis.cache_static_paint=args.axis_cache=='on'
        axis._static_axis_cache=None
    x=np.arange(args.samples)*.5
    y=1.65+.7*np.where(np.arange(args.samples)%20<10,1.,-1.)
    if args.signal=='noise':y=1.65+.7*np.random.default_rng(719).uniform(-1,1,args.samples)
    frames=({'CH1':y},{'CH1':1.65+(y-1.65)*.8})
    if args.channels==2:
        second=1.65+.4*np.cos(np.arange(args.samples)*.1)
        frames[0]['CH2']=second;frames[1]['CH2']=1.65+(second-1.65)*.8
    view=w.plot_widget.getViewBox();view.setRange(xRange=(x[0],x[-1]),yRange=(0,3.3),padding=0)
    w.scope_cursors.channels[0].setCurrentText('CH1');w.scope_cursors.channels[1].setCurrentText(channels[-1])
    w.scope_cursors.enable(0,True);w.scope_cursors.enable(1,True)
    w.scope_cursors.states[0].x=float(x[len(x)//4]);w.scope_cursors.states[1].x=float(x[len(x)*3//4])
    w.scope_cursors.active=None
    costs=[];paints=[];exposure=[];state=dict(submitted=0,published=-1,fresh=0)
    original=w.plot_widget.paint_observer
    def painted(ms):
        original(ms);r=getattr(w,'temporal_raster',None)
        published=r.published if r else 0
        if state['published']!=published:
            state['fresh']+=1;state['published']=published
        paints.append(ms);exposure.append(bool(w.windowHandle().isExposed()))
    w.plot_widget.paint_observer=painted
    def tick():
        before=time.perf_counter();w._draw_display_frame(x,frames[state['submitted']%2],channels)
        state['submitted']+=1;costs.append((time.perf_counter()-before)*1000)
    feed=QtCore.QTimer();feed.setInterval(16);feed.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
    feed.timeout.connect(tick);feed.start()
    warm=QtCore.QEventLoop();QtCore.QTimer.singleShot(1000,warm.quit);warm.exec()
    costs.clear();paints.clear();exposure.clear();state['fresh']=0
    began=time.perf_counter()
    loop=QtCore.QEventLoop();QtCore.QTimer.singleShot(args.seconds*1000,loop.quit);loop.exec()
    elapsed=time.perf_counter()-began;feed.stop()
    measured_fresh=state['fresh'];measured_costs=list(costs);measured_paints=list(paints);measured_exposure=list(exposure)
    # Publish one known raw frame before capture, including CPU worker latency.
    w._draw_display_frame(x,frames[0],channels)
    settle=QtCore.QEventLoop();QtCore.QTimer.singleShot(500,settle.quit);settle.exec()
    w.scope_cursors.update_frame(x,frames[0],channels);qt.processEvents()
    def capture(name):
        if isinstance(viewport,QtOpenGLWidgets.QOpenGLWidget):
            # Read the completed scene without an empty viewport paintGL.
            viewport.makeCurrent();dpr=viewport.devicePixelRatioF()
            image=QtGui.QImage(round(viewport.width()*dpr),round(viewport.height()*dpr),QtGui.QImage.Format.Format_RGBA8888)
            functions=viewport.context().functions();functions.glFinish()
            functions.glReadPixels(0,0,image.width(),image.height(),0x1908,0x1401,image.bits())
            viewport.doneCurrent();image=image.flipped(QtCore.Qt.Orientation.Vertical)
        else:image=viewport.grab().toImage()
        image.save(str(out/name))
    capture('plot.png')
    interactions={}
    if args.interact:
        view.setXRange(float(x[len(x)//5]),float(x[len(x)*4//5]),padding=0)
        w._draw_display_frame(x,frames[0],channels)
        settle=QtCore.QEventLoop();QtCore.QTimer.singleShot(500,settle.quit);settle.exec()
        w.scope_cursors.arm(0)
        scene=view.mapViewToScene(QtCore.QPointF(float(x[len(x)*2//5]),1.5))
        position=w.plot_widget.mapFromScene(scene)
        QtTest.QTest.mouseMove(viewport,position,20)
        QtTest.QTest.mouseClick(viewport,QtCore.Qt.MouseButton.LeftButton,QtCore.Qt.KeyboardModifier.NoModifier,position)
        qt.processEvents()
        cursor=w.scope_cursors.states[0];index=int(np.searchsorted(x,cursor.x))
        interactions=dict(zoom_range=view.viewRange()[0],mouse_cursor_fixed=w.scope_cursors.active is None,
            mouse_cursor_valid=cursor.valid,mouse_cursor_x=cursor.x,
            cursor_on_raw_sample=bool(index<len(x) and x[index]==cursor.x and y[index]==cursor.y))
        capture('zoom.png')
    compatibility={}
    if args.compatibility:
        before=[(c.enabled,c.x) for c in w.scope_cursors.states]
        modes=[]
        for mode in (1,2,3):
            w.spectral.set_mode(mode);qt.processEvents()
            pause=QtCore.QEventLoop();QtCore.QTimer.singleShot(100,pause.quit);pause.exec()
            modes.append(dict(mode=mode,gpu_hidden=not getattr(w.temporal_raster,'gpu_item',w.temporal_raster.item).isVisible()))
        w.spectral.set_mode(0);w._draw_display_frame(x,frames[0],channels);qt.processEvents()
        restored=[(c.enabled,c.x) for c in w.scope_cursors.states]==before
        styles=[]
        for style in ('Intenso','Suave'):
            w.trace_style_combo.setCurrentText(style);w._draw_display_frame(x,frames[0],channels)
            pause=QtCore.QEventLoop();QtCore.QTimer.singleShot(500,pause.quit);pause.exec()
            styles.append(dict(style=style,gpu_hidden=not getattr(w.temporal_raster,'gpu_item',w.temporal_raster.item).isVisible(),error=w.temporal_raster.error_message))
        w.trace_style_combo.setCurrentText('Rápido');w._draw_display_frame(x,frames[0],channels);qt.processEvents()
        compatibility=dict(view_switches=modes,cursor_bank_restored=restored,styles=styles)
    recovery={}
    if args.restore_cpu and args.backend=='gpu':
        viewport=restore_cpu_viewport(w)
        w._draw_display_frame(x,frames[0],channels)
        settle=QtCore.QEventLoop();QtCore.QTimer.singleShot(1000,settle.quit);settle.exec()
        w.scope_cursors.update_frame(x,frames[0],channels);qt.processEvents()
        recovery=dict(cpu_viewport=not isinstance(viewport,QtOpenGLWidgets.QOpenGLWidget),
            counter_registered=viewport in w._display_fps.views,
            cursor_valid=all(c.valid for c in w.scope_cursors.states),
            gpu_trace_hidden=not w.temporal_raster.gpu_item.isVisible())
        capture('cpu_restored.png')
    raster=w.temporal_raster
    report=dict(backend=args.backend,valid_context=valid,samples=args.samples,
        axis_cache=args.axis_cache,interactions=interactions,recovery=recovery,channels=args.channels,compatibility=compatibility,signal=args.signal,
        seconds=elapsed,fresh_scene_fps=measured_fresh/elapsed,
        submit_ms_median=float(np.median(measured_costs)),scene_paint_ms_median=float(np.median(measured_paints)),
        exposed_fraction=float(np.mean(measured_exposure)),published=raster.published,
        gpu_frames=getattr(raster,'gpu_frames',0),fallback_frames=getattr(raster,'fallback_frames',0),
        cursors=[dict(enabled=c.enabled,valid=c.valid,x=c.x,y=c.y) for c in w.scope_cursors.states],
        raw_cursor_samples=len(w.scope_cursors.frame[0]) if w.scope_cursors.frame else 0,
        dpr=w.plot_widget.devicePixelRatioF(),errors=raster.error_message,
        note='Actual plot/axes/grid/cursors and immutable raw snapshots, simulated input. Excludes acquisition and history extraction; CPU worker timing differs from synchronous GPU.')
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
    w.close();qt.processEvents()
    return 0


if __name__=='__main__':raise SystemExit(main())
